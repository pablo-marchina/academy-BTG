from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Dict, List, Optional

import requests

from ..config import settings

logger = logging.getLogger(__name__)

BRAPI_BASE = "https://brapi.dev/api"
CACHE: Dict[str, Any] = {}


def _get_token() -> str:
    return settings.BRAPI_TOKEN or ""


def cotar_ticker(ticker: str) -> Optional[Dict[str, Any]]:
    cache_key = f"quote_{ticker}"
    if cache_key in CACHE:
        age = (datetime.now() - CACHE[cache_key]["ts"]).total_seconds()
        if age < 300:
            return CACHE[cache_key]["data"]

    try:
        params = {"token": _get_token()} if _get_token() else {}
        resp = requests.get(
            f"{BRAPI_BASE}/quote/{ticker}",
            params=params,
            timeout=10,
        )
        resp.raise_for_status()
        data = resp.json()
        result = data.get("results", [{}])[0] if data.get("results") else None
        if result:
            CACHE[cache_key] = {"data": result, "ts": datetime.now()}
        return result
    except Exception as e:
        logger.warning(f"Erro ao cotar {ticker}: {e}")
        return None


def cotar_ibovespa() -> Optional[float]:
    result = cotar_ticker("^BVSP")
    if result:
        return result.get("regularMarketPrice")
    return None


def cotar_multiplos(tickers: List[str]) -> Dict[str, Optional[Dict[str, Any]]]:
    resultados = {}
    for t in tickers:
        r = cotar_ticker(t)
        if r:
            resultados[t] = r
    return resultados


def obter_preco_emissor(emissor: str) -> Optional[float]:
    ticker_map = {
        "petrobras": "PETR4", "vale": "VALE3", "itau": "ITUB4",
        "bradesco": "BBDC4", "santander": "SANB11", "btg": "BPAC11",
        "jbs": "JBSS3", "energia": "ENGI11", "eletrobras": "ELET3",
        "weg": "WEGE3", "magalu": "MGLU3", "americanas": "AMER3",
        "embraer": "EMBR3", "cosan": "CSAN3", "raizen": "RAIZ4",
        "vibra": "VBBR3", "ultrapar": "UGPA3",
    }
    for chave, ticker in ticker_map.items():
        if chave in emissor.lower():
            result = cotar_ticker(ticker)
            if result:
                return result.get("regularMarketPrice")
    return None
