from __future__ import annotations

import csv
import logging
import re
from dataclasses import dataclass
from html.parser import HTMLParser
from io import StringIO
from pathlib import Path
from typing import Iterable

from ..models.raw import RawOffer

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IndicadorFII:
    ticker: str
    segmento_fii: str | None = None
    patrimonio_mm: float | None = None
    dividend_yield: float | None = None
    p_vp: float | None = None
    liquidez_diaria_mm: float | None = None
    preco_tela: float | None = None


class _TabelaHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._em_celula = False
        self._celula = []
        self._linha = []
        self.linhas: list[list[str]] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"td", "th"}:
            self._em_celula = True
            self._celula = []

    def handle_data(self, data: str) -> None:
        if self._em_celula:
            self._celula.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"td", "th"} and self._em_celula:
            self._linha.append(_limpar_texto(" ".join(self._celula)))
            self._em_celula = False
        elif tag == "tr":
            if any(c for c in self._linha):
                self.linhas.append(self._linha)
            self._linha = []


def carregar_indicadores_fii(caminho: str | Path) -> dict[str, IndicadorFII]:
    caminho = Path(caminho)
    if not caminho.exists():
        logger.warning("[FII] Arquivo de indicadores nao encontrado: %s", caminho)
        return {}

    texto = caminho.read_text(encoding="utf-8")
    if caminho.suffix.lower() in {".html", ".htm"}:
        return parse_indicadores_fii_html(texto)
    if caminho.suffix.lower() == ".csv":
        return parse_indicadores_fii_csv(texto)

    logger.warning("[FII] Formato de indicadores nao suportado: %s", caminho.suffix)
    return {}


def parse_indicadores_fii_html(html: str) -> dict[str, IndicadorFII]:
    parser = _TabelaHTMLParser()
    parser.feed(html)
    return _parse_linhas(parser.linhas)


def parse_indicadores_fii_csv(csv_texto: str) -> dict[str, IndicadorFII]:
    leitor = csv.reader(StringIO(csv_texto))
    return _parse_linhas(list(leitor))


def enriquecer_ofertas_fii(
    ofertas: Iterable[RawOffer],
    indicadores: dict[str, IndicadorFII],
) -> list[RawOffer]:
    enriquecidas = []
    for oferta in ofertas:
        metadata = dict(oferta.metadata or {})
        ticker = _ticker_da_oferta(oferta, metadata)
        indicador = indicadores.get(ticker)
        if indicador and _is_fii(oferta, metadata):
            metadata.setdefault("ticker", indicador.ticker)
            _setdefault(metadata, "segmento_fii", indicador.segmento_fii)
            _setdefault(metadata, "patrimonio_mm", indicador.patrimonio_mm)
            _setdefault(metadata, "dividend_yield", indicador.dividend_yield)
            _setdefault(metadata, "p_vp", indicador.p_vp)
            _setdefault(metadata, "liquidez_diaria_mm", indicador.liquidez_diaria_mm)
            _setdefault(metadata, "preco_tela", indicador.preco_tela)
            metadata.setdefault("fonte_indicadores_fii", "indicadores_fii")
            oferta.metadata = metadata
        enriquecidas.append(oferta)
    return enriquecidas


def _parse_linhas(linhas: list[list[str]]) -> dict[str, IndicadorFII]:
    if not linhas:
        return {}

    cabecalho_idx = _achar_cabecalho(linhas)
    if cabecalho_idx is None:
        return {}

    cabecalho = [_normalizar_coluna(c) for c in linhas[cabecalho_idx]]
    resultado: dict[str, IndicadorFII] = {}

    for linha in linhas[cabecalho_idx + 1:]:
        if not any(linha):
            continue
        valores = {cabecalho[i]: linha[i] for i in range(min(len(cabecalho), len(linha)))}
        ticker = _normalizar_ticker(_get_col(valores, "ticker", "codigo", "fundo", "papel"))
        if not ticker:
            continue
        resultado[ticker] = IndicadorFII(
            ticker=ticker,
            segmento_fii=_get_col(valores, "segmento", "setor", "segmento_fii"),
            patrimonio_mm=_parse_monetario_mm(_get_col(valores, "patrimonio", "patrimonio_liquido", "pl")),
            dividend_yield=_parse_percentual(_get_col(valores, "dividend_yield", "dy", "yield")),
            p_vp=_parse_decimal(_get_col(valores, "p_vp", "p/vp", "pvp")),
            liquidez_diaria_mm=_parse_monetario_mm(_get_col(valores, "liquidez", "liquidez_diaria", "volume_medio")),
            preco_tela=_parse_decimal(_get_col(valores, "preco", "preco_atual", "cotacao")),
        )

    return resultado


def _achar_cabecalho(linhas: list[list[str]]) -> int | None:
    for i, linha in enumerate(linhas[:10]):
        normalizada = {_normalizar_coluna(c) for c in linha}
        if normalizada & {"ticker", "codigo", "fundo", "papel"}:
            return i
    return None


def _get_col(valores: dict[str, str], *nomes: str) -> str | None:
    for nome in nomes:
        valor = valores.get(_normalizar_coluna(nome))
        if valor not in (None, ""):
            return valor
    return None


def _normalizar_coluna(valor: str) -> str:
    valor = _limpar_texto(valor).lower()
    valor = valor.replace("%", "").replace("/", "_")
    valor = re.sub(r"[^a-z0-9_]+", "_", valor)
    return re.sub(r"_+", "_", valor).strip("_")


def _limpar_texto(valor: str | None) -> str:
    return " ".join(str(valor or "").replace("\xa0", " ").split())


def _normalizar_ticker(valor: str | None) -> str:
    texto = _limpar_texto(valor).upper()
    match = re.search(r"\b[A-Z]{4}11\b", texto)
    return match.group(0) if match else ""


def _parse_percentual(valor: str | None) -> float | None:
    numero = _parse_decimal(valor)
    if numero is None:
        return None
    return numero / 100 if numero > 1 else numero


def _parse_monetario_mm(valor: str | None) -> float | None:
    texto = _limpar_texto(valor).lower()
    numero = _parse_decimal(texto)
    if numero is None:
        return None
    if "bi" in texto or "bilh" in texto:
        return numero * 1000
    if "mi" in texto or "milh" in texto:
        return numero
    return numero / 1_000_000 if numero > 100_000 else numero


def _parse_decimal(valor: str | None) -> float | None:
    texto = _limpar_texto(valor)
    if not texto or texto in {"-", "n/a", "N/A"}:
        return None

    match = re.search(r"-?\d+(?:[.,]\d+)?", texto.replace(".", "").replace(",", "."))
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def _is_fii(oferta: RawOffer, metadata: dict) -> bool:
    return str(oferta.produto or "").lower() == "fii" or bool(_ticker_da_oferta(oferta, metadata))


def _ticker_da_oferta(oferta: RawOffer, metadata: dict) -> str:
    return _normalizar_ticker(metadata.get("ticker") or oferta.codigo or oferta.emissor)


def _setdefault(metadata: dict, chave: str, valor) -> None:
    if valor is not None and metadata.get(chave) in (None, ""):
        metadata[chave] = valor
