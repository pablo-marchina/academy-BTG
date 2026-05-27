from __future__ import annotations

import logging
import unicodedata
from typing import Any, Dict, List

from ..config import settings
from ..extractors.documentos_pdf import (
    campos_faltantes_oferta,
    classificar_documento,
    inventario_documento,
    score_documento,
)
from ..extractors.structured import extrair_prospecto
from ..utils.serialization import to_json_safe

logger = logging.getLogger(__name__)


CAMPOS_MERGE_OFERTA = {
    "emissor",
    "produto",
    "indexador",
    "taxa_raw",
    "spread_bps",
    "vencimento",
    "prazo_meses",
    "rating",
    "coordenador",
    "isin",
    "isento_ir",
    "publico_alvo",
    "cronograma",
    "preco_oferta",
    "administrador",
    "gestor",
    "custodiante",
    "escriturador",
    "ticker",
    "rating_agencia",
    "garantias",
    "lastro",
    "valor_total",
    "valor_nominal",
    "quantidade_total",
    "patrimonio_liquido",
    "numero_cotas",
    "valor_patrimonial_por_cota",
    "inicio_reserva",
    "fim_reserva",
    "liquidacao",
    "destinacao_recursos",
    "subordinacao",
}


def _documento_por_caminho(documentos: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    return {
        str(d.get("caminho_local")): d
        for d in documentos
        if d.get("caminho_local")
    }


def _normalizar_chave(valor: Any) -> str:
    texto = str(valor or "").lower().strip()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(ch for ch in texto if not unicodedata.combining(ch))
    return " ".join(texto.split())


def _merge_extracoes_nas_ofertas(state: Dict[str, Any], extracoes: List[Dict[str, Any]]) -> None:
    ofertas = state.get("ofertas", [])
    if not ofertas:
        return

    docs_por_caminho = _documento_por_caminho(state.get("documentos", []))
    ofertas_por_codigo = _ofertas_por_codigo(ofertas)
    ofertas_por_emissor = {
        _normalizar_chave(o.get("emissor")): o
        for o in ofertas
        if o.get("emissor")
    }

    for extracao in extracoes:
        extraido = extracao.get("extraido", {}) or {}
        doc = docs_por_caminho.get(str(extracao.get("caminho_pdf")), {})
        candidatos = [
            doc.get("codigo_oferta"),
            doc.get("oferta_id"),
            extraido.get("isin"),
        ]
        oferta = next((ofertas_por_codigo.get(str(c)) for c in candidatos if c), None)
        if oferta is None:
            for emissor in [doc.get("emissor"), extraido.get("emissor")]:
                chave = _normalizar_chave(emissor)
                if chave in ofertas_por_emissor:
                    oferta = ofertas_por_emissor[chave]
                    break
        if oferta is None and len(ofertas) == 1:
            oferta = ofertas[0]
        if oferta is None:
            oferta = _oferta_da_extracao(extracao, doc, extraido)
            if oferta is None:
                continue
            ofertas.append(oferta)
            ofertas_por_codigo[str(oferta.get("codigo") or oferta.get("id") or "")] = oferta

        evidencias = oferta.setdefault("evidencias", {})
        metadata = oferta.setdefault("metadata", {})
        metadata.setdefault("documentos_analisados", []).append(_inventario_doc(doc))
        for campo in CAMPOS_MERGE_OFERTA:
            valor = extraido.get(campo)
            if valor in (None, "", [], False):
                continue
            if not oferta.get(campo):
                oferta[campo] = valor
            metadata.setdefault(campo, valor)
            _registrar_fonte_pdf(metadata, campo, valor, extracao, doc)
            evidencia = _evidencia_campo(extracao, campo)
            evidencias[campo] = {
                "documento_id": doc.get("id") or doc.get("codigo_oferta") or "",
                "caminho_pdf": extracao.get("caminho_pdf", ""),
                "pagina": evidencia.get("pagina"),
                "confianca": extraido.get("confidence_score"),
                "evidencia": evidencia.get("trecho") or (extracao.get("texto_amostra") or "")[:600],
            }

        if extraido.get("volume_total") and not oferta.get("volume_mm"):
            try:
                oferta["volume_mm"] = round(float(extraido["volume_total"]) / 1_000_000, 2)
            except (TypeError, ValueError):
                pass


def _oferta_da_extracao(extracao: Dict[str, Any], doc: Dict[str, Any], extraido: Dict[str, Any]) -> Dict[str, Any] | None:
    if not extraido.get("emissor") or not extraido.get("produto"):
        return None
    codigo = extraido.get("isin") or doc.get("id") or doc.get("codigo_oferta") or extracao.get("caminho_pdf")
    oferta = {
        "id": codigo,
        "codigo": codigo,
        "fonte": "cvm_pdf",
        "produto": extraido.get("produto"),
        "emissor": extraido.get("emissor"),
        "indexador": extraido.get("indexador") or "",
        "taxa_raw": extraido.get("taxa_raw") or "",
        "spread_bps": extraido.get("spread_bps"),
        "vencimento": extraido.get("vencimento") or "",
        "rating": extraido.get("rating"),
        "coordenador": extraido.get("coordenador"),
        "isin": extraido.get("isin"),
        "url_origem": doc.get("url") or "",
        "metadata": {
            "documento_id": doc.get("id"),
            "codigo_oferta_documento": doc.get("codigo_oferta"),
            "caminho_pdf": extracao.get("caminho_pdf"),
            "confidence_score": extraido.get("confidence_score"),
            "documentos_analisados": [_inventario_doc(doc)],
        },
    }
    metadata = oferta["metadata"]
    for campo in CAMPOS_MERGE_OFERTA:
        valor = extraido.get(campo)
        if valor in (None, "", [], False):
            continue
        metadata.setdefault(campo, valor)
        _registrar_fonte_pdf(metadata, campo, valor, extracao, doc)
    if extraido.get("volume_total"):
        try:
            oferta["volume_mm"] = round(float(extraido["volume_total"]) / 1_000_000, 2)
            metadata.setdefault("valor_total", float(extraido["volume_total"]))
        except (TypeError, ValueError):
            pass
    return oferta


def node_extrair_documentos(state: Dict[str, Any]) -> Dict[str, Any]:
    documentos = state.get("documentos", [])
    if not documentos:
        logger.info("[Documentos] Nenhum documento para extrair")
        return state

    inventario = []
    docs_analisaveis = []
    ofertas_por_codigo = _ofertas_por_codigo(state.get("ofertas", []))
    for d in sorted(documentos, key=lambda doc: _prioridade_documento(doc, ofertas_por_codigo)):
        caminho = d.get("caminho_local")
        if not caminho:
            item = inventario_documento(d, status="nao_analisado", motivo="sem_pdf_local")
            inventario.append(item)
            _registrar_inventario_no_doc(d, item)
            continue
        docs_analisaveis.append(d)

    if not docs_analisaveis:
        logger.info("[Documentos] Nenhum PDF disponivel")
        state["inventario_documentos"] = inventario
        return state

    limite = max(0, int(settings.MAX_PDF_EXTRACTIONS or 0))
    docs_para_extrair = docs_analisaveis if limite == 0 else docs_analisaveis[:limite]
    docs_por_limite = [] if limite == 0 else docs_analisaveis[limite:]
    for d in docs_por_limite:
        item = inventario_documento(d, status="nao_analisado", motivo="nao_analisado_por_limite")
        inventario.append(item)
        _registrar_inventario_no_doc(d, item)

    logger.info(
        f"[Documentos] Extraindo {len(docs_para_extrair)}/{len(docs_analisaveis)} PDFs "
        f"(MAX_PDF_EXTRACTIONS={settings.MAX_PDF_EXTRACTIONS})..."
    )
    extracoes = []
    for doc in docs_para_extrair:
        caminho = doc.get("caminho_local")
        oferta_ref = _oferta_do_documento(doc, ofertas_por_codigo)
        lacunas = campos_faltantes_oferta(oferta_ref)
        tipo = classificar_documento(doc)
        try:
            resultado = extrair_prospecto(
                caminho,
                max_paginas=50,
                tipo_documento=tipo,
                lacunas=lacunas,
            )
            serializado = to_json_safe(resultado)
            extracoes.append(serializado)
            item = inventario_documento(
                doc,
                status="analisado" if serializado.get("sucesso") else "analisado_sem_evidencia_util",
                motivo="" if serializado.get("sucesso") else _motivo_sem_sucesso(serializado),
                paginas_total=serializado.get("paginas_total"),
                paginas_extraidas=serializado.get("paginas_extraidas"),
                campos_extraidos=_campos_extraidos(serializado),
            )
            item["paginas_relevantes"] = serializado.get("paginas_relevantes", [])
            inventario.append(item)
            _registrar_inventario_no_doc(doc, item)
        except Exception as e:
            logger.error(f"[Documentos] Erro extraindo {caminho}: {e}")
            item = inventario_documento(doc, status="erro_extracao", motivo=str(e)[:300])
            inventario.append(item)
            _registrar_inventario_no_doc(doc, item)

    state["extracoes"] = extracoes
    state["inventario_documentos"] = inventario
    state["documentos"] = documentos
    _merge_extracoes_nas_ofertas(state, extracoes)
    sucessos = sum(1 for e in extracoes if e.get("sucesso"))
    logger.info(f"[Documentos] {sucessos}/{len(extracoes)} extracoes bem-sucedidas")
    return state


def _prioridade_documento(doc: Dict[str, Any], ofertas_por_codigo: dict[str, dict] | None = None) -> tuple[int, str]:
    oferta = _oferta_do_documento(doc, ofertas_por_codigo or {})
    return score_documento(doc, campos_faltantes_oferta(oferta))


def _ofertas_por_codigo(ofertas: list[dict]) -> dict[str, dict]:
    idx = {}
    for oferta in ofertas:
        meta = oferta.get("metadata") or {}
        for chave in [oferta.get("codigo"), oferta.get("id"), meta.get("id_requerimento")]:
            if chave:
                idx[str(chave)] = oferta
    return idx


def _oferta_do_documento(doc: dict, ofertas_por_codigo: dict[str, dict]) -> dict | None:
    for chave in [doc.get("codigo_oferta"), doc.get("oferta_id"), doc.get("id")]:
        if chave and str(chave) in ofertas_por_codigo:
            return ofertas_por_codigo[str(chave)]
    return None


def _campos_extraidos(extracao: dict) -> list[str]:
    extraido = extracao.get("extraido") or {}
    return sorted(
        campo
        for campo, valor in extraido.items()
        if campo != "erros" and valor not in (None, "", [], False)
    )


def _motivo_sem_sucesso(extracao: dict) -> str:
    extraido = extracao.get("extraido") or {}
    erros = extraido.get("erros") or []
    if erros:
        return "; ".join(str(e) for e in erros[:3])[:300]
    if not extracao.get("tamanho_texto"):
        return "pdf_sem_texto_extraivel"
    return "sem_campos_suficientes_aprovados"


def _registrar_inventario_no_doc(doc: dict, item: dict) -> None:
    meta = dict(doc.get("metadata") or {})
    meta["inventario_documental"] = item
    meta["tipo_documento_classificado"] = item.get("tipo")
    meta["status_extracao"] = item.get("status_extracao")
    meta["motivo_extracao"] = item.get("motivo")
    doc["metadata"] = meta


def _inventario_doc(doc: dict) -> dict:
    meta = doc.get("metadata") or {}
    return meta.get("inventario_documental") or inventario_documento(doc, status="pendente")


def _evidencia_campo(extracao: dict, campo: str) -> dict:
    evidencias = extracao.get("evidencias") or {}
    info = evidencias.get(campo) if isinstance(evidencias, dict) else {}
    return info if isinstance(info, dict) else {}


def _registrar_fonte_pdf(metadata: dict, campo: str, valor: Any, extracao: dict, doc: dict) -> None:
    evidencia = _evidencia_campo(extracao, campo)
    fontes = metadata.setdefault("campo_fontes", {})
    if campo in fontes:
        return
    fontes[campo] = {
        "fonte": "cvm_sre_documento" if doc.get("fonte") == "cvm_sre" else (doc.get("fonte") or "pdf"),
        "status": "observado",
        "documento_id": doc.get("id") or doc.get("codigo_oferta") or "",
        "caminho_pdf": extracao.get("caminho_pdf", ""),
        "pagina": evidencia.get("pagina"),
        "evidencia": evidencia.get("trecho") or str(valor)[:300],
        "match_method": "documento_vinculado",
        "match_confidence": extracao.get("extraido", {}).get("confidence_score"),
        "observed": True,
        "source_rank": 10 if doc.get("fonte") == "cvm_sre" else 80,
    }
