from __future__ import annotations

import copy
import re
from datetime import date, datetime
from typing import Any

from ..collectors.source_catalog import source_category, source_rank
from ..models.raw import RawOffer
from .produto_map import normalizar_produto

FIELD_ALIASES = {
    "id": "codigo",
    "codigo_oferta": "codigo",
    "cod_oferta": "codigo",
    "codigo_negociacao": "ticker",
    "papel": "ticker",
    "cnpjEmissor": "cnpj_emissor",
    "razao_social": "razao_social_cnpj",
    "tipo_produto": "produto",
    "tipo_valor_mobiliario": "produto",
    "nome_emissor": "emissor",
    "ofertante": "emissor",
    "remuneracao": "taxa_raw",
    "rentabilidade": "taxa_raw",
    "taxa": "taxa_raw",
    "data_vencimento": "vencimento",
    "classificacao_risco": "rating",
    "coordenador_lider": "coordenador",
    "volume": "volume_mm",
    "volume_total": "volume_mm",
    "valor_total": "volume_mm",
    "spread": "spread_curva_bps",
    "spread_bps": "spread_curva_bps",
    "score": "score_atratividade",
    "score_total": "score_atratividade",
    "segmento": "segmento_fii",
    "dy": "dividend_yield",
    "yield": "dividend_yield",
    "pvp": "p_vp",
    "preco_mercado": "preco_tela",
    "liquidez_mm": "liquidez_diaria_mm",
}


def consolidar_oferta(oferta: RawOffer | dict[str, Any]) -> RawOffer:
    dados = oferta.model_dump() if hasattr(oferta, "model_dump") else dict(oferta)
    meta = _meta(dados.get("metadata"))
    bruto = copy.deepcopy(dados)
    extras: dict[str, Any] = {}

    for origem in (dados, meta):
        for chave, valor in list(origem.items()):
            destino = FIELD_ALIASES.get(chave, chave)
            if destino == "produto" and _presente(valor):
                valor = normalizar_produto(str(valor))
            if destino in dados and _presente(valor) and not _presente(dados.get(destino)):
                dados[destino] = _coerce(destino, valor)
            elif destino != "metadata" and _presente(valor):
                extras[destino] = _json_safe(_coerce(destino, valor))
            if _presente(valor):
                _adicionar_candidato(meta, destino, valor, dados.get("fonte") or meta.get("fonte"), "coleta")

    if _presente(dados.get("produto")):
        dados["produto"] = normalizar_produto(str(dados["produto"]))
    fonte = dados.get("fonte") or meta.get("fonte") or ""
    meta.setdefault("raw_payloads", []).append(_json_safe(bruto))
    meta.setdefault("dados_extras", {}).update(extras)
    meta["categoria_fonte"] = source_category(fonte)
    meta["source_rank"] = source_rank(fonte)
    dados["metadata"] = meta
    return RawOffer(**{k: v for k, v in dados.items() if k in RawOffer.model_fields})


def mesclar_ofertas(base: RawOffer, nova: RawOffer) -> RawOffer:
    base = consolidar_oferta(base)
    nova = consolidar_oferta(nova)
    meta_base = _meta(base.metadata)
    meta_nova = _meta(nova.metadata)
    rank_base = source_rank(base.fonte)
    rank_nova = source_rank(nova.fonte)

    for campo in RawOffer.model_fields:
        if campo == "metadata":
            continue
        atual = getattr(base, campo, None)
        candidato = getattr(nova, campo, None)
        if not _presente(candidato):
            continue
        _adicionar_candidato(meta_base, campo, candidato, nova.fonte, "merge")
        if not _presente(atual) or (rank_nova < rank_base and campo not in {"id", "codigo", "data_coleta"}):
            setattr(base, campo, candidato)

    meta_base = mesclar_metadata(meta_base, meta_nova)
    meta_base.setdefault("fontes_mescladas", [])
    for fonte in [base.fonte, nova.fonte, *(meta_nova.get("fontes_mescladas") or [])]:
        if fonte and fonte not in meta_base["fontes_mescladas"]:
            meta_base["fontes_mescladas"].append(fonte)
    base.metadata = meta_base
    return base


def mesclar_metadata(meta_atual: dict[str, Any] | None, meta_nova: dict[str, Any] | None) -> dict[str, Any]:
    atual = _meta(meta_atual)
    nova = _meta(meta_nova)
    for chave, valor in nova.items():
        if chave == "campo_candidatos":
            for campo, candidatos in (valor or {}).items():
                for candidato in candidatos if isinstance(candidatos, list) else [candidatos]:
                    _adicionar_candidato(
                        atual,
                        campo,
                        candidato.get("valor") if isinstance(candidato, dict) else candidato,
                        candidato.get("fonte") if isinstance(candidato, dict) else nova.get("fonte"),
                        candidato.get("status") if isinstance(candidato, dict) else "merge",
                        candidato.get("confianca") if isinstance(candidato, dict) else None,
                    )
            continue
        if chave in {"raw_payloads", "fontes_mescladas", "documentos_analisados"}:
            atual.setdefault(chave, [])
            for item in valor if isinstance(valor, list) else [valor]:
                if item not in atual[chave]:
                    atual[chave].append(item)
            continue
        if isinstance(atual.get(chave), dict) and isinstance(valor, dict):
            atual[chave] = mesclar_metadata(atual[chave], valor)
        elif _presente(valor) and not _presente(atual.get(chave)):
            atual[chave] = _json_safe(valor)
    return atual


def registrar_candidatos_dict(meta: dict[str, Any], dados: dict[str, Any], fonte: str, status: str = "observado") -> dict[str, Any]:
    meta = _meta(meta)
    for chave, valor in dados.items():
        destino = FIELD_ALIASES.get(chave, chave)
        if _presente(valor):
            _adicionar_candidato(meta, destino, valor, fonte, status)
    return meta


def _adicionar_candidato(meta: dict[str, Any], campo: str, valor: Any, fonte: str | None, status: str, confianca: float | None = None) -> None:
    if campo == "metadata" or not _presente(valor):
        return
    candidatos = meta.setdefault("campo_candidatos", {}).setdefault(campo, [])
    item = {
        "valor": _json_safe(_coerce(campo, valor)),
        "fonte": fonte or "desconhecida",
        "status": status,
        "confianca": confianca,
        "source_rank": source_rank(fonte),
    }
    assinatura = (str(item["valor"]), item["fonte"], item["status"])
    existentes = {(str(c.get("valor")), c.get("fonte"), c.get("status")) for c in candidatos if isinstance(c, dict)}
    if assinatura not in existentes:
        candidatos.append(item)


def _coerce(campo: str, valor: Any) -> Any:
    if campo in {
        "volume_mm",
        "patrimonio_mm",
        "dividend_yield",
        "p_vp",
        "preco_oferta",
        "preco_tela",
        "liquidez_diaria_mm",
        "desconto_premio_tela_pct",
        "spread_curva_bps",
        "score_atratividade",
    }:
        numero = _numero(valor)
        if numero is not None:
            if campo == "volume_mm" and numero > 100_000:
                return round(numero / 1_000_000, 4)
            return numero
    if campo in {"codigo", "isin", "ticker"}:
        return str(valor).strip().upper()
    return valor


def _numero(valor: Any) -> float | None:
    if isinstance(valor, (int, float)):
        return float(valor)
    texto = str(valor or "").strip().replace("R$", "").replace("%", "")
    texto = re.sub(r"\s*(mi|mm|milhoes|milhões)\s*$", "", texto, flags=re.I)
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        return float(texto)
    except ValueError:
        return None


def _meta(valor: Any) -> dict[str, Any]:
    return copy.deepcopy(valor) if isinstance(valor, dict) else {}


def _presente(valor: Any) -> bool:
    if valor is None:
        return False
    if isinstance(valor, str):
        return valor.strip() != ""
    if isinstance(valor, (list, tuple, set, dict)):
        return len(valor) > 0
    return True


def _json_safe(valor: Any) -> Any:
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    if isinstance(valor, dict):
        return {str(k): _json_safe(v) for k, v in valor.items()}
    if isinstance(valor, (list, tuple, set)):
        return [_json_safe(v) for v in valor]
    return valor


def consolidar_oferta_com_prospecto(codigo_oferta: str) -> dict[str, Any]:
    from ..db.engine import SessionLocal
    from ..db.models import Oferta as OfertaDB, ProspectoExtracao, ProspectoPDF

    session = SessionLocal()
    try:
        oferta_db = (
            session.query(OfertaDB)
            .filter(OfertaDB.codigo == codigo_oferta)
            .first()
        )
        if not oferta_db:
            return {"codigo": codigo_oferta, "taxa_estimada": True, "erro": "Oferta não encontrada"}

        extracao = (
            session.query(ProspectoExtracao)
            .join(ProspectoPDF, ProspectoExtracao.pdf_id == ProspectoPDF.id)
            .filter(
                ProspectoPDF.codigo_oferta == codigo_oferta,
                ProspectoExtracao.status == "OK",
            )
            .first()
        )

        dados: dict[str, Any] = {c.name: getattr(oferta_db, c.name) for c in OfertaDB.__table__.columns if getattr(oferta_db, c.name) is not None}

        if extracao and extracao.termos_json:
            termos = extracao.termos_json
            dados["taxa_estimada"] = False
            if "taxa" in termos:
                dados["taxa_raw"] = str(termos["taxa"])
            if "indexador" in termos:
                dados["indexador"] = termos["indexador"]
            if "prazo_meses" in termos:
                dados["prazo"] = termos["prazo_meses"]
            dados["metadados_fonte"] = {
                "fonte": "prospecto",
                "pagina": termos.get("pagina_dos_termos"),
                "trecho": termos.get("trecho_dos_termos"),
                "url_pdf": None,
                "data_extracao": extracao.criado_em.isoformat() if extracao.criado_em else None,
            }
        else:
            dados["taxa_estimada"] = True
            dados["metadados_fonte"] = {
                "fonte": "estimado",
                "pagina": None,
                "trecho": None,
                "url_pdf": None,
                "data_extracao": None,
            }

        return dados
    finally:
        session.close()
