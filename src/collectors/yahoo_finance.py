"""
Yahoo Finance collector for real-time FII market data.
Fetches current price, dividend yield for Brazilian FIIs via yfinance.
"""
from __future__ import annotations

import logging
import re

from src.config import settings

logger = logging.getLogger(__name__)


class YahooFIIQuote:
    ticker: str
    preco: float | None = None
    dividend_yield: float | None = None
    p_vp: float | None = None
    patrimonio_mm: float | None = None
    volume_medio: float | None = None
    market_cap: float | None = None
    beta: float | None = None
    dividend_date: str | None = None
    ex_dividend_date: str | None = None
    fifty_two_week_high: float | None = None
    fifty_two_week_low: float | None = None
    fifty_day_avg: float | None = None
    two_hundred_day_avg: float | None = None
    sector: str | None = None
    industry: str | None = None
    long_business_summary: str | None = None
    book_value: float | None = None
    debt_to_equity: float | None = None
    return_on_equity: float | None = None
    fonte: str = "yahoo_finance"

    def __init__(
        self,
        ticker: str,
        preco: float | None = None,
        dividend_yield: float | None = None,
        p_vp: float | None = None,
        patrimonio_mm: float | None = None,
        volume_medio: float | None = None,
        market_cap: float | None = None,
        beta: float | None = None,
        dividend_date: str | None = None,
        ex_dividend_date: str | None = None,
        fifty_two_week_high: float | None = None,
        fifty_two_week_low: float | None = None,
        fifty_day_avg: float | None = None,
        two_hundred_day_avg: float | None = None,
        sector: str | None = None,
        industry: str | None = None,
        long_business_summary: str | None = None,
        book_value: float | None = None,
        debt_to_equity: float | None = None,
        return_on_equity: float | None = None,
    ):
        self.ticker = ticker
        self.preco = preco
        self.dividend_yield = dividend_yield
        self.p_vp = p_vp
        self.patrimonio_mm = patrimonio_mm
        self.volume_medio = volume_medio
        self.market_cap = market_cap
        self.beta = beta
        self.dividend_date = dividend_date
        self.ex_dividend_date = ex_dividend_date
        self.fifty_two_week_high = fifty_two_week_high
        self.fifty_two_week_low = fifty_two_week_low
        self.fifty_day_avg = fifty_day_avg
        self.two_hundred_day_avg = two_hundred_day_avg
        self.sector = sector
        self.industry = industry
        self.long_business_summary = long_business_summary
        self.book_value = book_value
        self.debt_to_equity = debt_to_equity
        self.return_on_equity = return_on_equity


async def coletar_yahoo_fii(tickers: list[str]) -> dict[str, YahooFIIQuote]:
    import yfinance as yf

    resultado: dict[str, YahooFIIQuote] = {}
    for ticker in tickers:
        t = ticker.strip().upper()
        if not re.match(settings.YF_TICKER_PATTERN, t):
            continue
        try:
            yt = yf.Ticker(f"{t}{settings.YF_BR_SUFFIX}")
            info = yt.info
            if not info:
                continue
            quote = _parse_info(t, info)
            if quote:
                resultado[t] = quote
        except Exception as e:
            logger.debug(f"[Yahoo] {t}: {e}")
    return resultado


def _parse_info(ticker: str, info: dict) -> YahooFIIQuote | None:
    preco = info.get("regularMarketPrice") or info.get("currentPrice") or info.get("previousClose")
    dy = info.get("dividendYield")
    dividend_yield = dy if dy is not None else None
    p_vp = info.get("priceToBook")
    total_assets = info.get("totalAssets")
    patrimonio_mm = total_assets / 1_000_000 if total_assets is not None else None
    volume = info.get("averageDailyVolume10Day") or info.get("avgVolume")
    mc = info.get("marketCap")
    market_cap = mc / 1_000_000 if mc is not None else None
    beta = info.get("beta")
    dd = info.get("dividendDate")
    edd = info.get("exDividendDate")
    dividend_date = str(dd) if dd else None
    ex_dividend_date = str(edd) if edd else None
    fwh = info.get("fiftyTwoWeekHigh")
    fwl = info.get("fiftyTwoWeekLow")
    fda = info.get("fiftyDayAverage")
    tda = info.get("twoHundredDayAverage")
    bv = info.get("bookValue")
    dte = info.get("debtToEquity")
    roe = info.get("returnOnEquity")
    return YahooFIIQuote(
        ticker=ticker,
        preco=float(preco) if preco is not None else None,
        dividend_yield=float(dividend_yield) if dividend_yield is not None else None,
        p_vp=float(p_vp) if p_vp is not None else None,
        patrimonio_mm=float(patrimonio_mm) if patrimonio_mm is not None else None,
        volume_medio=float(volume) if volume is not None else None,
        market_cap=float(market_cap) if market_cap is not None else None,
        beta=float(beta) if beta is not None else None,
        dividend_date=dividend_date,
        ex_dividend_date=ex_dividend_date,
        fifty_two_week_high=float(fwh) if fwh is not None else None,
        fifty_two_week_low=float(fwl) if fwl is not None else None,
        fifty_day_avg=float(fda) if fda is not None else None,
        two_hundred_day_avg=float(tda) if tda is not None else None,
        sector=info.get("sector"),
        industry=info.get("industry"),
        long_business_summary=info.get("longBusinessSummary"),
        book_value=float(bv) if bv is not None else None,
        debt_to_equity=float(dte) if dte is not None else None,
        return_on_equity=float(roe) if roe is not None else None,
    )


async def coletar_yahoo_history(tickers: list[str], period: str | None = None) -> dict[str, dict]:
    period = period or settings.YF_DEFAULT_HISTORY_PERIOD
    """Coleta histórico de preços via yfinance."""
    import yfinance as yf

    resultado = {}
    for ticker in tickers:
        t = ticker.strip().upper()
        if not re.match(settings.YF_TICKER_PATTERN, t):
            continue
        try:
            yt = yf.Ticker(f"{t}{settings.YF_BR_SUFFIX}")
            hist = yt.history(period=period)
            if hist is not None and not hist.empty:
                resultado[t] = {
                    "high": hist["High"].tolist(),
                    "low": hist["Low"].tolist(),
                    "close": hist["Close"].tolist(),
                    "volume": hist["Volume"].tolist(),
                    "dates": [str(d.date()) for d in hist.index],
                }
        except Exception as e:
            logger.debug(f"[Yahoo] history {t}: {e}")
    return resultado


async def coletar_yahoo_dividends(tickers: list[str]) -> dict[str, list]:
    """Coleta histórico de dividendos via yfinance."""
    import yfinance as yf

    resultado = {}
    for ticker in tickers:
        t = ticker.strip().upper()
        if not re.match(settings.YF_TICKER_PATTERN, t):
            continue
        try:
            yt = yf.Ticker(f"{t}{settings.YF_BR_SUFFIX}")
            divs = yt.dividends
            if divs is not None and not divs.empty:
                resultado[t] = [
                    {"date": str(d.date()), "value": float(v)}
                    for d, v in divs.items()
                ]
        except Exception as e:
            logger.debug(f"[Yahoo] dividends {t}: {e}")
    return resultado


async def coletar_yahoo_balanco(tickers: list[str]) -> dict[str, dict]:
    """Coleta balanço patrimonial via yfinance."""
    import yfinance as yf

    resultado = {}
    for ticker in tickers:
        t = ticker.strip().upper()
        if not re.match(settings.YF_TICKER_PATTERN, t):
            continue
        try:
            yt = yf.Ticker(f"{t}{settings.YF_BR_SUFFIX}")
            bs = yt.balance_sheet
            if bs is not None and not bs.empty:
                resultado[t] = bs.to_dict()
        except Exception as e:
            logger.debug(f"[Yahoo] balanco {t}: {e}")
    return resultado
