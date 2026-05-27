from __future__ import annotations

import logging
import time
from datetime import datetime, timedelta
from typing import Any, Optional

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)

CACHE_TTL_MIN = 360
CACHE: dict[str, tuple[dict, datetime]] = {}

URL_BASE = "https://www.fundamentus.com.br/fii_resumo.php?papel={ticker}"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
    "Accept-Language": "pt-BR,pt;q=0.9",
}

FII_FIELDS = [
    "nome", "segmento", "cotacao", "ffo_yield", "dividend_yield",
    "p_vp", "vacancia_fisica", "vacancia_financeira", "liquidez_diaria",
    "patrimonio_liquido", "valor_patrimonial_cota", "numero_cotistas",
]


def _parse_float(texto: str) -> Optional[float]:
    if not texto:
        return None
    s = texto.strip().replace("R$", "").replace("%", "").replace(".", "").replace(",", ".").replace(" ", "")
    try:
        return float(s)
    except (ValueError, TypeError):
        return None


def _parse_int(texto: str) -> Optional[int]:
    v = _parse_float(texto)
    if v is not None:
        return int(v)
    return None


def _get_cache(ticker: str) -> Optional[dict]:
    item = CACHE.get(ticker.upper())
    if item and datetime.now() - item[1] < timedelta(minutes=CACHE_TTL_MIN):
        return item[0]
    return None


def _set_cache(ticker: str, dados: dict) -> None:
    CACHE[ticker.upper()] = (dados, datetime.now())


def coletar_fii(ticker: str) -> Optional[dict]:
    ticker = ticker.upper().strip()
    cached = _get_cache(ticker)
    if cached:
        return cached

    url = URL_BASE.format(ticker=ticker)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=15)
        resp.raise_for_status()
    except requests.RequestException as e:
        logger.warning("Fundamentus offline para %s: %s", ticker, e)
        return None

    soup = BeautifulSoup(resp.text, "html.parser")
    tabela = soup.find("table", {"class": "w3-table"})
    if not tabela:
        logger.warning("Tabela nao encontrada para %s", ticker)
        return None

    linhas = tabela.find_all("tr")
    dados = {"ticker": ticker, "coletado_em": datetime.now().isoformat()}
    mapa = {
        "nome": ("Nome", str),
        "segmento": ("Segmento", str),
        "cotacao": ("Cotacao", _parse_float),
        "ffo_yield": ("FFO Yield", _parse_float),
        "dividend_yield": ("Dividend Yield", _parse_float),
        "p_vp": ("P/VP", _parse_float),
        "vacancia_fisica": ("Vacancia Fisica", _parse_float),
        "vacancia_financeira": ("Vacancia Financeira", _parse_float),
        "liquidez_diaria": ("Liquidez", _parse_float),
        "patrimonio_liquido": ("Patrimonio Liquido", _parse_float),
        "valor_patrimonial_cota": ("V/P Cota", _parse_float),
        "numero_cotistas": ("N. de Cotistas", _parse_int),
    }

    for linha in linhas:
        celulas = linha.find_all("td")
        if len(celulas) >= 2:
            rotulo = celulas[0].get_text(strip=True)
            valor_texto = celulas[1].get_text(strip=True)
            for campo, (rotulo_esperado, parser) in mapa.items():
                if rotulo == rotulo_esperado:
                    dados[campo] = parser(valor_texto) if parser != str else valor_texto
                    break

    _set_cache(ticker, dados)
    time.sleep(2)
    return dados


def coletar_fii_lote(tickers: list[str]) -> list[dict]:
    resultados = []
    for t in tickers:
        d = coletar_fii(t)
        if d:
            resultados.append(d)
    return resultados


def dados_por_segmento(segmento: str) -> list[dict]:
    return []
