from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

CVM_SRE_BASE = "https://web.cvm.gov.br/sre-publico-cvm/rest"

HEADERS = {
    "Content-Type": "application/json",
    "Accept": "application/json",
    "Referer": "https://web.cvm.gov.br/sre-publico-cvm/",
    "Origin": "https://web.cvm.gov.br",
}


def _buscar_documentos_sre(id_requerimento: str) -> List[Dict[str, Any]]:
    try:
        resp = requests.get(
            f"{CVM_SRE_BASE}/sitePublico/pesquisar/documentosPublicados/{id_requerimento}",
            headers=HEADERS,
            timeout=15,
        )
        resp.raise_for_status()
        data = resp.json()
        documentos = data if isinstance(data, list) else data.get("documentos", [])
        return [d for d in documentos if "prospecto" in (d.get("categoria") or "").lower()]
    except Exception as e:
        logger.warning(f"Erro ao buscar documentos SRE para {id_requerimento}: {e}")
        return []


def _buscar_documentos_emissor(url_emissor: str) -> List[Dict[str, Any]]:
    if not url_emissor:
        return []
    try:
        resp = requests.get(url_emissor, timeout=10)
        resp.raise_for_status()
        return [{"url": url_emissor, "fonte": "emissor_ri"}]
    except Exception as e:
        logger.warning(f"Erro ao acessar RI do emissor {url_emissor}: {e}")
        return []


def descobrir_prospectos(
    id_requerimento: str,
    url_emissor: Optional[str] = None,
) -> List[Dict[str, Any]]:
    documentos = []

    if url_emissor:
        docs_emissor = _buscar_documentos_emissor(url_emissor)
        documentos.extend(docs_emissor)
        logger.debug(f"RI emissor retornou {len(docs_emissor)} documentos")

    docs_sre = _buscar_documentos_sre(id_requerimento)
    documentos.extend(docs_sre)
    logger.debug(f"SRE retornou {len(docs_sre)} prospectos para {id_requerimento}")

    if not documentos:
        logger.info(f"Nenhum prospecto encontrado para {id_requerimento}")

    return documentos
