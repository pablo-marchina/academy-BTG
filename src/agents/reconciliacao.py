from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from sqlalchemy.orm import Session

from ..collectors.source_catalog import source_rank
from ..config import settings
from ..db.models import Documento, ExtracaoCampo, Oferta

SOURCE_RANK = {
    "cvm_sre_documento": 10,
    "cvm_sre": 20,
    "cvm_resolucao160": 30,
    "cvm_oferta": 30,
    "cvm": 40,
    "cvm_ipe": 40,
    "btg_jina": 50,
    "xp_jina": 50,
    "genial_jina": 50,
}

FIELD_MAP = {
    "indexador": "indexador",
    "taxa_raw": "taxa_raw",
    "vencimento": "vencimento",
    "rating": "rating",
    "rating_agencia": "rating_agencia",
    "garantias": "garantias",
    "lastro": "lastro",
    "coordenador": "coordenador",
    "ticker": "ticker",
    "isin": "isin",
    "publico_alvo": "publico_alvo",
    "preco_oferta": "preco_oferta",
    "administrador": "administrador",
    "gestor": "gestor",
    "custodiante": "custodiante",
    "escriturador": "escriturador",
    "volume_total": "volume_mm",
    "valor_total": "valor_total",
    "valor_nominal": "valor_nominal",
    "quantidade_total": "quantidade_total",
    "patrimonio_liquido": "patrimonio_liquido",
    "numero_cotas": "numero_cotas",
    "valor_patrimonial_por_cota": "valor_patrimonial_por_cota",
    "inicio_reserva": "inicio_reserva",
    "fim_reserva": "fim_reserva",
    "liquidacao": "liquidacao",
    "destinacao_recursos": "destinacao_recursos",
    "subordinacao": "subordinacao",
    "spread_bps": "spread_curva_bps",
}

INDEXADORES = {
    "DI": "CDI",
    "TAXA DI": "CDI",
    "CDI": "CDI",
    "IPCA": "IPCA",
    "SELIC": "SELIC",
    "IGP-M": "IGP-M",
    "IGPM": "IGP-M",
    "PRE": "PRE",
    "PRÉ": "PRE",
}

MATCH_FORTE_TICKER = {"id_requerimento", "codigo", "id"}
FONTES_DOCUMENTO_OFICIAL = {"cvm_sre", "cvm"}


@dataclass(frozen=True)
class CampoFonte:
    oferta_id: str
    campo: str
    valor: Any
    fonte: str
    documento_id: str
    pagina: int | None
    confianca: float | None
    match_method: str
    status: str


def reconciliar_extracoes(session: Session) -> int:
    ofertas = session.query(Oferta).all()
    documentos = {d.id: d for d in session.query(Documento).all()}
    index = _criar_indices(ofertas)
    atualizadas = 0

    for extracao in session.query(ExtracaoCampo).all():
        campo_destino = FIELD_MAP.get(extracao.campo)
        if not campo_destino:
            continue
        documento = documentos.get(extracao.documento_id or "")
        oferta, match_method = _encontrar_oferta(extracao, documento, index)
        valor, status = _validar_valor(campo_destino, extracao.valor_normalizado or extracao.valor, extracao.evidencia)
        if campo_destino == "ticker" and status == "aprovado":
            status = _validar_match_ticker(oferta, documento, match_method, extracao.evidencia)
        _anotar_extracao(extracao, oferta, documento, match_method, status, valor)
        if oferta is None or status != "aprovado":
            continue
        if _aplicar_valor(oferta, campo_destino, valor, documento):
            atualizadas += 1

    _anotar_lacunas(ofertas)
    session.commit()
    return atualizadas


def _criar_indices(ofertas: list[Oferta]) -> dict[str, dict[str, Oferta]]:
    indices: dict[str, dict[str, Oferta]] = {
        "codigo": {},
        "id": {},
        "isin": {},
        "id_requerimento": {},
        "cnpj": {},
        "nome": {},
    }
    for oferta in ofertas:
        meta = oferta.metadata_json if isinstance(oferta.metadata_json, dict) else {}
        for chave, valor in {
            "codigo": oferta.codigo,
            "id": oferta.id,
            "isin": oferta.isin,
            "id_requerimento": meta.get("id_requerimento"),
            "cnpj": meta.get("cnpj") or meta.get("cnpj_emissor"),
        }.items():
            if valor:
                indices[chave][_normalizar_codigo(valor)] = oferta
        if oferta.emissor:
            nome = _normalizar_nome(oferta.emissor)
            if nome and nome not in indices["nome"]:
                indices["nome"][nome] = oferta
    return indices


def _encontrar_oferta(
    extracao: ExtracaoCampo,
    documento: Documento | None,
    index: dict[str, dict[str, Oferta]],
) -> tuple[Oferta | None, str]:
    candidatos = [
        ("id_requerimento", extracao.oferta_id),
        ("id_requerimento", documento.oferta_id if documento else None),
        ("codigo", extracao.oferta_id),
        ("codigo", documento.codigo_oferta if documento else None),
        ("id", extracao.oferta_id),
        ("isin", extracao.valor_normalizado if extracao.campo == "isin" else None),
        ("cnpj", documento.codigo_oferta if documento else None),
    ]
    for tipo, valor in candidatos:
        if valor:
            oferta = index.get(tipo, {}).get(_normalizar_codigo(valor))
            if oferta:
                return oferta, tipo

    if documento and documento.emissor:
        nome = _normalizar_nome(documento.emissor)
        oferta = index["nome"].get(nome)
        if oferta:
            return oferta, "nome_exato"
        if settings.ALLOW_FUZZY_NAME_MATCH:
            matches = [o for n, o in index["nome"].items() if _nome_contem(nome, n)]
            if len(matches) == 1:
                return matches[0], "nome_contencao"
            if len(matches) > 1:
                return None, "match_ambiguo"

    return None, "sem_match"


def _validar_valor(campo: str, valor: Any, evidencia: str | None = None) -> tuple[Any, str]:
    texto = " ".join(str(valor or "").split())
    if not texto or texto in {"None", "False", "[]", "{}"}:
        return None, "vazio"
    if campo == "indexador":
        normalizado = INDEXADORES.get(texto.upper())
        return (normalizado, "aprovado") if normalizado else (None, "valor_rejeitado")
    if campo == "taxa_raw":
        padrao = r"\b(?:CDI|DI|Taxa DI|IPCA|SELIC|IGP-?M|PR[EÉ])\b.{0,30}\d{1,3}(?:[,.]\d{1,4})?\s*%"
        return (texto, "aprovado") if re.search(padrao, texto, re.IGNORECASE) else (None, "valor_rejeitado")
    if campo == "rating":
        if texto.upper() == "A":
            return None, "valor_rejeitado"
        rating_ok = re.fullmatch(r"(?:br)?(?:AAA|AA[+-]?|A[+-]?|BBB[+-]?)", texto, flags=re.IGNORECASE)
        contexto = str(evidencia or "").lower()
        tem_contexto = any(p in contexto for p in ["rating", "classifica", "fitch", "moody", "standard", "s&p"])
        return (texto, "aprovado") if rating_ok and tem_contexto else (None, "valor_rejeitado")
    if campo == "coordenador":
        baixo = texto.lower()
        termos = ["banco", "corretora", "dtvm", "distribuidora", "invest", "btg", "itau", "itaú", "santander", "xp", "bradesco", "safra"]
        ruim = baixo in {"lider", "líder", "da oferta"} or len(texto) > 180
        return (texto, "aprovado") if not ruim and any(t in baixo for t in termos) else (None, "valor_rejeitado")
    if campo in {
        "volume_mm",
        "preco_oferta",
        "valor_total",
        "valor_nominal",
        "quantidade_total",
        "patrimonio_liquido",
        "numero_cotas",
        "valor_patrimonial_por_cota",
    }:
        try:
            numero = float(str(valor).replace(",", "."))
            if campo == "volume_mm":
                return (round(numero / 1_000_000, 2), "aprovado") if numero > 100_000 else (numero, "aprovado")
            return (numero, "aprovado") if numero > 0 else (None, "valor_rejeitado")
        except ValueError:
            return None, "valor_rejeitado"
    if campo == "spread_curva_bps":
        try:
            return float(str(valor).replace(",", ".")), "aprovado"
        except ValueError:
            return None, "valor_rejeitado"
    if campo == "isin":
        return (texto, "aprovado") if re.fullmatch(r"BR[A-Z0-9]{10}", texto) else (None, "valor_rejeitado")
    if campo == "ticker":
        contexto = str(evidencia or "")
        ticker_ok = re.fullmatch(r"[A-Z]{4}11", texto.upper()) is not None
        contexto_ok = re.search(
            r"(c[oó]digo\s+de\s+negocia[cç][aã]o|ticker|negociad[ao]s?\s+sob\s+o\s+c[oó]digo)",
            contexto,
            re.IGNORECASE,
        )
        return (texto.upper(), "aprovado") if ticker_ok and contexto_ok else (None, "valor_rejeitado")
    if campo in {"inicio_reserva", "fim_reserva", "liquidacao"}:
        return (texto, "aprovado") if re.fullmatch(r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}/\d{4}", texto) else (None, "valor_rejeitado")
    if campo in {
        "publico_alvo",
        "administrador",
        "gestor",
        "custodiante",
        "escriturador",
        "rating_agencia",
        "garantias",
        "lastro",
        "destinacao_recursos",
        "subordinacao",
    }:
        return (texto, "aprovado") if 4 <= len(texto) <= 240 else (None, "valor_rejeitado")
    return texto, "aprovado"


def _validar_match_ticker(oferta: Oferta | None, documento: Documento | None, match_method: str, evidencia: str | None) -> str:
    if oferta is None:
        return "sem_match"
    produto = str(oferta.produto or "").lower()
    if produto not in {"fii", "cotas_de_fii", "cotas de fundo de investimento imobiliario"}:
        return "produto_nao_fii"
    if match_method not in MATCH_FORTE_TICKER:
        return "match_fraco_para_ticker"
    if not documento or documento.fonte not in FONTES_DOCUMENTO_OFICIAL:
        return "fonte_nao_oficial_para_ticker"
    if not evidencia:
        return "sem_evidencia_ticker"
    return "aprovado"


def _aplicar_valor(oferta: Oferta, campo: str, valor: Any, documento: Documento | None) -> bool:
    atual = getattr(oferta, campo, None) if hasattr(oferta, campo) else (oferta.metadata_json or {}).get(campo)
    if atual not in (None, ""):
        return False
    meta = dict(oferta.metadata_json or {})
    if hasattr(oferta, campo):
        setattr(oferta, campo, valor)
    else:
        meta[campo] = valor
    fontes = dict(meta.get("campo_fontes") or {})
    fonte = "cvm_sre_documento" if documento and documento.fonte == "cvm_sre" else (documento.fonte if documento else "extracao")
    fontes[campo] = {
        "fonte": fonte,
        "documento_id": documento.id if documento else "",
        "source_rank": source_rank(fonte),
    }
    meta["campo_fontes"] = fontes
    lacunas = dict(meta.get("lacuna_motivos") or {})
    lacunas.pop(campo, None)
    meta["lacuna_motivos"] = lacunas
    oferta.metadata_json = meta
    return True


def _anotar_extracao(
    extracao: ExtracaoCampo,
    oferta: Oferta | None,
    documento: Documento | None,
    match_method: str,
    status: str,
    valor: Any,
) -> None:
    meta = dict(extracao.metadata_json or {})
    fonte = "cvm_sre_documento" if documento and documento.fonte == "cvm_sre" else (documento.fonte if documento else "")
    meta.update(
        {
            "campo_fonte": {
                "oferta_id": oferta.codigo if oferta else "",
                "campo": FIELD_MAP.get(extracao.campo, extracao.campo),
                "valor": valor,
                "fonte": fonte,
                "documento_id": documento.id if documento else "",
                "pagina": extracao.pagina,
                "confianca": extracao.confianca,
                "match_method": match_method,
                "status": status,
            },
            "match_method": match_method,
            "source_rank": source_rank(fonte),
        }
    )
    extracao.metadata_json = meta
    extracao.status_revisao = "auto" if status == "aprovado" and oferta else status
    if oferta:
        extracao.oferta_id = oferta.codigo or oferta.id
        if status != "aprovado":
            oferta_meta = dict(oferta.metadata_json or {})
            rejeitados = dict(oferta_meta.get("campo_rejeitado") or {})
            rejeitados[FIELD_MAP.get(extracao.campo, extracao.campo)] = status
            oferta_meta["campo_rejeitado"] = rejeitados
            oferta.metadata_json = oferta_meta


def explicar_lacuna(oferta: Oferta, campo: str) -> str:
    meta = oferta.metadata_json if isinstance(oferta.metadata_json, dict) else {}
    if campo in {"ticker", "dividend_yield", "p_vp", "patrimonio_mm", "preco_tela"} and not oferta.ticker:
        return "ticker nao observado em documento oficial ou B3"
    if meta.get("campo_rejeitado", {}).get(campo):
        return "valor rejeitado por validacao"
    if meta.get("match_ambiguo"):
        return "match ambiguo"
    if meta.get("tem_documento_sre") or meta.get("id_requerimento"):
        return "documento sem campo aprovado"
    return "fonte nao fornece"


def _anotar_lacunas(ofertas: list[Oferta]) -> None:
    for oferta in ofertas:
        meta = dict(oferta.metadata_json or {})
        motivos = dict(meta.get("lacuna_motivos") or {})
        for campo in _campos_esperados(oferta):
            if getattr(oferta, campo, None) in (None, ""):
                motivos[campo] = explicar_lacuna(oferta, campo)
        meta["lacuna_motivos"] = motivos
        oferta.metadata_json = meta


def _campos_esperados(oferta: Oferta) -> list[str]:
    produto = str(oferta.produto or "").lower()
    if produto in {"fii", "cotas_de_fii", "cotas de fundo de investimento imobiliario"}:
        return ["ticker", "emissor", "status_ciclo", "patrimonio_mm", "dividend_yield", "p_vp", "preco_tela", "score_atratividade"]
    return ["emissor", "produto", "status_ciclo", "indexador", "taxa_raw", "spread_curva_bps", "vencimento", "rating", "coordenador", "volume_mm", "publico_alvo", "preco_oferta", "score_atratividade"]


def _normalizar_codigo(valor: Any) -> str:
    return re.sub(r"\D", "", str(valor or "")) or str(valor or "").strip()


def _normalizar_nome(valor: Any) -> str:
    texto = str(valor or "").lower().strip()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(ch for ch in texto if not unicodedata.combining(ch))
    texto = re.sub(r"[^a-z0-9 ]+", " ", texto)
    return " ".join(texto.split())


def _nome_contem(a: str, b: str) -> bool:
    return len(a) >= 18 and len(b) >= 18 and (a in b or b in a)
