from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests

logger = logging.getLogger(__name__)

ANBIMA_DATA_BASE = "https://data.anbima.com.br/api"


def obter_taxas_secundario(tipo: str = "cri") -> list[dict[str, Any]]:
    try:
        resp = requests.get(
            f"{ANBIMA_DATA_BASE}/{tipo}/series",
            params={"page": 0, "pageSize": 50},
            timeout=15,
        )
        if resp.status_code == 404:
            logger.info("[ANBIMA Secundario] Endpoint indisponivel para %s (404); seguindo sem taxas", tipo)
            return []
        if resp.status_code in {401, 403}:
            logger.warning("[ANBIMA Secundario] Sem permissao para %s (HTTP %s)", tipo, resp.status_code)
            return []
        resp.raise_for_status()
        data = resp.json()
        items = data if isinstance(data, list) else data.get("content", [])
        return [{
            "isin": item.get("codigoIsin") or item.get("isin", ""),
            "emissor": item.get("emissor", ""),
            "taxa_indicativa": item.get("taxaIndicativa") or item.get("taxaIndicativaCompra"),
            "taxa_compra": item.get("taxaIndicativaCompra"),
            "taxa_venda": item.get("taxaIndicativaVenda"),
            "indexador": item.get("indexador", ""),
            "data_referencia": item.get("dataReferencia", datetime.now().isoformat()),
            "fonte": f"ANBIMA Data - {tipo.upper()}",
        } for item in items if item.get("taxaIndicativa")]
    except Exception as e:
        logger.warning("Erro ao buscar taxas secundario ANBIMA %s: %s", tipo, e)
        return []


def obter_taxa_mercado_por_isin(isin: str) -> Optional[Dict[str, Any]]:
    try:
        resp = requests.get(
            f"{ANBIMA_DATA_BASE}/cri/{isin}/taxas-indicativas",
            timeout=10,
        )
        if resp.status_code == 404:
            logger.info("[ANBIMA Secundario] Taxa por ISIN nao encontrada: %s", isin)
            return None
        if resp.status_code in {401, 403}:
            logger.warning("[ANBIMA Secundario] Sem permissao para taxa por ISIN %s (HTTP %s)", isin, resp.status_code)
            return None
        resp.raise_for_status()
        data = resp.json()
        return {
            "isin": isin,
            "taxa_compra": data.get("taxaIndicativaCompra"),
            "taxa_venda": data.get("taxaIndicativaVenda"),
            "taxa_indicativa": data.get("taxaIndicativa"),
            "data": data.get("dataReferencia"),
        }
    except Exception as e:
        logger.warning("Erro ao buscar taxa ANBIMA para ISIN %s: %s", isin, e)
        return None
