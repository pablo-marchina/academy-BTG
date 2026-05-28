"""
Coletor BCB com fallback HTTP.
Usa bcb.sgs (thread) com fallback para API pública do BCB via HTTP.
"""
from __future__ import annotations

import asyncio
import logging
from datetime import date, timedelta
from typing import Dict, Optional

import httpx
import pandas as pd
from bcb import sgs

from src.config import settings

logger = logging.getLogger(__name__)

SGS_SERIES = settings.sgs_series
SGS_HTTP = f"{settings.BCB_BASE_URL}/dados/serie/bcdata.sgs.{{}}/dados?formato=json"
FOCUS_BASE = settings.BCB_OLINDA_URL


def _sgs_para_series(resp_json: list) -> pd.Series:
    vals = []
    for item in resp_json:
        try:
            vals.append(float(item.get("valor", 0)))
        except (ValueError, TypeError):
            continue
    return pd.Series(vals, name="valor")


class BCBCollector:
    name = "bcb"
    LOOKBACK_DIAS = settings.BCB_LOOKBACK_DAYS

    async def collect_macro(
        self,
        data_inicio: Optional[date] = None,
        data_fim: Optional[date] = None,
    ) -> Dict:
        data_fim_macro    = date.today()
        data_inicio_macro = data_fim_macro - timedelta(days=self.LOOKBACK_DIAS)

        series = await self._fetch_series(data_inicio_macro, data_fim_macro)

        resultado = {
            "series":       series,
            "selic_atual":  self._ultimo(series, "selic_meta"),
            "di_overnight": self._ultimo(series, "di_overnight"),
            "ipca_12m":     self._acum12m(series, "ipca_mensal"),
            "igpm_12m":     self._acum12m(series, "igpm_mensal"),
            "inpc_12m":     self._acum12m(series, "inpc_mensal"),
            "igp_di_12m":   self._acum12m(series, "igp_di_mensal"),
            "ipc_fipe":     self._ultimo(series, "ipc_fipe"),
            "ptax_dolar":   self._ultimo(series, "ptax_dolar"),
            "selic_acumulada_12m": self._ultimo(series, "selic_acumulada_12m"),
            "producao_industrial": self._ultimo(series, "producao_industrial"),
            "taxa_desemprego": self._ultimo(series, "taxa_desemprego"),
            "divida_liquida_sgp": self._ultimo(series, "divida_liquida_sgp"),
            "resultado_primario": self._ultimo(series, "resultado_primario"),
            "controle_credito": self._ultimo(series, "controle_credito"),
        }

        focus = await self._fetch_focus()
        resultado["focus"]            = focus
        resultado["selic_proxima"]    = self._selic_proxima(focus)
        resultado["ipca_proximo_12m"] = self._ipca_focus(focus)
        resultado["curva_di"]         = self._curva_di(resultado["selic_atual"], focus)
        resultado["regime_mercado"]   = self._regime(series)

        logger.info(
            f"[BCB] SELIC: {resultado['selic_atual']:.2f}% | "
            f"IPCA 12m: {resultado['ipca_12m']:.2f}% | "
            f"Regime: {resultado['regime_mercado']}"
        )
        return resultado

    # ------------------------------------------------------------------ #
    # SGS — tenta bcb.sgs (thread), fallback HTTP assíncrono              #
    # ------------------------------------------------------------------ #

    async def _fetch_series(self, inicio: date, fim: date) -> Dict[str, pd.Series]:
        series: Dict[str, pd.Series] = await asyncio.to_thread(
            self._fetch_series_sgs, inicio, fim
        )

        faltando = [n for n in SGS_SERIES if n not in series]
        if faltando:
            logger.info(f"[BCB] Fallback HTTP para: {faltando}")
            http_series = await self._fetch_series_http(inicio, fim, faltando)
            series.update(http_series)

        return series

    def _fetch_series_sgs(self, inicio: date, fim: date) -> Dict[str, pd.Series]:
        series: Dict[str, pd.Series] = {}
        try:
            df = sgs.get(
                codes=SGS_SERIES,
                start=inicio.strftime("%Y-%m-%d"),
                end=fim.strftime("%Y-%m-%d"),
            )
            for nome in SGS_SERIES:
                if nome in df.columns:
                    s = df[nome].dropna()
                    if not s.empty:
                        series[nome] = s
        except Exception as e:
            mensagem = str(e)
            if "Value(s) not found" in mensagem or "SGSNegocioException" in mensagem:
                logger.debug("[BCB] Bloco SGS incompleto; tentando series individualmente: %s", e)
            else:
                logger.warning(f"[BCB] Falha bloco SGS: {e}")

        for nome, codigo in SGS_SERIES.items():
            if nome in series:
                continue
            try:
                df = sgs.get(
                    {nome: codigo},
                    start=inicio.strftime("%Y-%m-%d"),
                    end=fim.strftime("%Y-%m-%d"),
                )
                if not df.empty:
                    series[nome] = df.iloc[:, 0].dropna()
            except Exception as e:
                logger.debug(f"[BCB] Série {nome} indisponível SGS: {e}")

        return series

    async def _fetch_series_http(
        self, inicio: date, fim: date, nomes: list[str]
    ) -> Dict[str, pd.Series]:
        series: Dict[str, pd.Series] = {}
        inicio_str = inicio.strftime("%d/%m/%Y")
        fim_str = fim.strftime("%d/%m/%Y")
        async with httpx.AsyncClient(timeout=settings.BCB_TIMEOUT) as client:
            for nome in nomes:
                codigo = SGS_SERIES[nome]
                url = SGS_HTTP.format(codigo)
                for tentativa in range(settings.HTTP_MAX_RETRIES):
                    try:
                        resp = await client.get(
                            url,
                            params={"dataInicial": inicio_str, "dataFinal": fim_str},
                        )
                        if resp.status_code == 200:
                            dados = resp.json()
                            if dados:
                                s = _sgs_para_series(dados)
                                if not s.empty:
                                    series[nome] = s
                            break
                    except Exception as e:
                        logger.debug(f"[BCB] HTTP {nome} (tentativa {tentativa+1}): {e}")
                    await asyncio.sleep(settings.HTTP_BACKOFF_BASE ** tentativa)
        return series

    # ------------------------------------------------------------------ #
    # Focus — OData sem filtro de data (fix do 400 Bad Request)          #
    # ------------------------------------------------------------------ #

    async def _fetch_focus(self) -> Dict:
        focus = {}
        async with httpx.AsyncClient(timeout=settings.BCB_TIMEOUT) as client:
            from datetime import datetime
            ano_atual = str(datetime.now().year)
            top = settings.BCB_FOCUS_TOP

            focus["selic"] = await self._odata(client, "ExpectativasMercadoSelic",
                filtro=f"contains(Reuniao,'{ano_atual}')",
                campos="Indicador,Data,Reuniao,Media,Mediana", top=top)
            if not focus.get("selic"):
                focus["selic"] = await self._odata(client, "ExpectativasMercadoSelic",
                    filtro=None, campos="Indicador,Data,Reuniao,Media,Mediana", top=top)

            focus["ipca"] = await self._odata(client, "ExpectativasMercadoInflacao12Meses",
                filtro="contains(Indicador,'IPCA')",
                campos="Indicador,Data,Media,Mediana", top=top, orderby="Data desc")

            focus["cambio"] = await self._odata(client, "ExpectativasMercadoCambio",
                filtro="contains(Indicador,'Cambio')",
                campos="Indicador,Data,Media,Mediana", top=top, orderby="Data desc")

            focus["igp_m"] = await self._odata(client, "ExpectativasMercadoIndice",
                filtro="contains(Indicador,'IGP-M')",
                campos="Indicador,Data,Media,Mediana", top=top, orderby="Data desc")

            focus["inpc"] = await self._odata(client, "ExpectativasMercadoIndice",
                filtro="contains(Indicador,'INPC')",
                campos="Indicador,Data,Media,Mediana", top=top, orderby="Data desc")

            focus["resultado_primario"] = await self._odata(client, "ExpectativasMercadoResultadoPrimario",
                filtro="contains(Indicador,'Resultado Primario')",
                campos="Indicador,Data,Media,Mediana", top=top, orderby="Data desc")

            focus["divida_liquida"] = await self._odata(client, "ExpectativasMercadoDividaLiquida",
                filtro="contains(Indicador,'Divida Liquida')",
                campos="Indicador,Data,Media,Mediana", top=top, orderby="Data desc")

            focus["pib_trimestral"] = await self._odata(client, "ExpectativasMercadoTrimestrais",
                filtro="contains(Indicador,'PIB')",
                campos="Indicador,Data,Media,Mediana", top=top, orderby="Data desc")

        n_selic = len(focus.get("selic", []))
        n_ipca = len(focus.get("ipca", []))
        n_outros = sum(len(v) for k, v in focus.items() if k not in ("selic", "ipca"))
        logger.info(f"[BCB] Focus: SELIC={n_selic}, IPCA={n_ipca}, outros={n_outros}")
        return focus

    async def _odata(
        self, client: httpx.AsyncClient,
        endpoint: str, filtro: Optional[str],
        campos: str, top: int = 5, orderby: str = "",
    ) -> list:
        params = {
            "$top":     str(top),
            "$format":  "json",
            "$select":  campos,
        }
        if orderby:
            params["$orderby"] = orderby
        if filtro:
            params["$filter"] = filtro

        for tentativa in range(settings.HTTP_MAX_RETRIES):
            try:
                resp = await client.get(f"{FOCUS_BASE}/{endpoint}", params=params)
                if resp.status_code == 200:
                    return resp.json().get("value", [])
                logger.debug(f"[BCB Focus] {endpoint}: HTTP {resp.status_code} (tentativa {tentativa+1}/{settings.HTTP_MAX_RETRIES})")
                if resp.status_code != 503:
                    break
            except Exception as e:
                logger.debug(f"[BCB Focus] {endpoint}: {e} (tentativa {tentativa+1}/{settings.HTTP_MAX_RETRIES})")
            await asyncio.sleep(settings.HTTP_BACKOFF_BASE ** tentativa)
        return []

    # ------------------------------------------------------------------ #
    # Helpers                                                              #
    # ------------------------------------------------------------------ #

    def _ultimo(self, series: Dict, nome: str) -> float:
        try:
            return round(float(series[nome].iloc[-1]), 4)
        except Exception:
            return 0.0

    def _acum12m(self, series: Dict, nome: str) -> float:
        try:
            s = series[nome].iloc[-12:]
            return round(float(((1 + s / 100).prod() - 1) * 100), 4)
        except Exception:
            return 0.0

    def _selic_proxima(self, focus: Dict) -> float:
        try:
            for r in focus.get("selic", []):
                if r.get("Indicador") != "Selic":
                    continue
                v = r.get("Mediana") or r.get("Media")
                if v:
                    return round(float(v), 2)
        except Exception:
            pass
        return 0.0

    def _ipca_focus(self, focus: Dict) -> float:
        try:
            for r in focus.get("ipca", []):
                if r.get("Indicador") == "IPCA":
                    v = r.get("Media") or r.get("Mediana")
                    if v:
                        return round(float(v), 2)
        except Exception:
            pass
        return 0.0

    def _curva_di(self, selic: float, focus: Dict) -> Dict[int, float]:
        if selic <= 0:
            return {}
        target = self._selic_proxima(focus) or selic * 0.95
        return {
            p: round(selic + (target - selic) * f, 4)
            for p, f in settings.CURVA_DI_PAIRS
        }

    def _regime(self, series: Dict) -> str:
        try:
            s = series.get("selic_meta")
            if s is not None and len(s) >= settings.REGIME_MIN_POINTS:
                v = float(s.iloc[-1]) - float(s.iloc[-3])
                if v > settings.REGIME_ABERTURA_THRESHOLD:
                    return "abertura_spreads"
                if v < settings.REGIME_FECHAMENTO_THRESHOLD:
                    return "fechamento_spreads"
        except Exception:
            pass
        return "neutro"

    def _ultimo_n(self, series: Dict, nome: str, n: int = 1) -> float:
        """Retorna o valor mais recente de uma série."""
        try:
            s = series.get(nome)
            if s is not None and len(s) >= n:
                return round(float(s.iloc[-n]), 4)
        except Exception:
            pass
        return 0.0
