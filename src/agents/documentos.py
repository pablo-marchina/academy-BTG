from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, List

from ..config import settings
from ..extractors.structured import extrair_prospecto
from ..models.extracted import ExtracaoResult
from ..utils.serialization import to_json_safe

logger = logging.getLogger(__name__)


CAMPOS_MERGE_OFERTA = {
    "emissor",
    "produto",
    "indexador",
    "taxa_raw",
    "vencimento",
    "prazo_meses",
    "rating",
    "coordenador",
    "isin",
    "isento_ir",
}


def _documento_por_caminho(documentos: List[Dict[str, Any]]) -> Dict[str, Dict[str, Any]]:
    return {
        str(d.get("caminho_local")): d
        for d in documentos
        if d.get("caminho_local")
    }


def _merge_extracoes_nas_ofertas(state: Dict[str, Any], extracoes: List[Dict[str, Any]]) -> None:
    ofertas = state.get("ofertas", [])
    if not ofertas:
        return

    docs_por_caminho = _documento_por_caminho(state.get("documentos", []))
    ofertas_por_codigo = {
        str(o.get("codigo") or o.get("id") or ""): o
        for o in ofertas
        if o.get("codigo") or o.get("id")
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
        if oferta is None and len(ofertas) == 1:
            oferta = ofertas[0]
        if oferta is None:
            continue

        evidencias = oferta.setdefault("evidencias", {})
        for campo in CAMPOS_MERGE_OFERTA:
            valor = extraido.get(campo)
            if valor in (None, "", [], False):
                continue
            if not oferta.get(campo):
                oferta[campo] = valor
            evidencias[campo] = {
                "documento_id": doc.get("id") or doc.get("codigo_oferta") or "",
                "caminho_pdf": extracao.get("caminho_pdf", ""),
                "confianca": extraido.get("confidence_score"),
                "evidencia": (extracao.get("texto_amostra") or "")[:600],
            }

        if extraido.get("volume_total") and not oferta.get("volume_mm"):
            try:
                oferta["volume_mm"] = round(float(extraido["volume_total"]) / 1_000_000, 2)
            except (TypeError, ValueError):
                pass


def node_extrair_documentos(state: Dict[str, Any]) -> Dict[str, Any]:
    documentos = state.get("documentos", [])
    if not documentos:
        logger.info("[Documentos] Nenhum documento para extrair")
        return state

    caminhos_pdf = []
    for d in documentos:
        caminho = d.get("caminho_local")
        if not caminho:
            continue
        caminhos_pdf.append(caminho)

    if not caminhos_pdf:
        logger.info("[Documentos] Nenhum PDF disponível")
        return state

    logger.info(f"[Documentos] Extraindo {len(caminhos_pdf)} PDFs...")
    extracoes = []
    for caminho in caminhos_pdf[:10]:
        try:
            resultado = extrair_prospecto(caminho, max_paginas=50)
            extracoes.append(to_json_safe(resultado))
        except Exception as e:
            logger.error(f"[Documentos] Erro extraindo {caminho}: {e}")

    state["extracoes"] = extracoes
    _merge_extracoes_nas_ofertas(state, extracoes)
    sucessos = sum(1 for e in extracoes if e.get("sucesso"))
    logger.info(f"[Documentos] {sucessos}/{len(extracoes)} extrações bem-sucedidas")
    return state
