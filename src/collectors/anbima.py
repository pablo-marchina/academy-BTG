"""
Coletor ANBIMA — OAuth2 corrigido.

Fix: Authorization: Basic base64(client_id:client_secret) + body JSON
     (não form-encoded como estava antes)
"""
from __future__ import annotations

import base64
import logging
from datetime import date, datetime, timedelta
from typing import List, Optional, Tuple

import httpx

from ..config import settings
from ..models.raw import RawDocument, RawOffer
from .base import BaseCollector

logger = logging.getLogger(__name__)

INDEXADOR_MAP = {
    "CDI": "cdi+", "% CDI": "cdi+", "DI": "cdi+", "DI+": "cdi+",
    "IPCA": "ipca+", "IPCA+": "ipca+",
    "PRÉ": "pre", "PRE": "pre", "PREFIXADO": "pre",
    "IGPM": "igpm+", "IGP-M": "igpm+", "IGP-M+": "igpm+",
    "SELIC": "selic+", "SELIC+": "selic+",
}

TOKEN_ENDPOINT = f"{settings.ANBIMA_BASE_URL}{settings.ANBIMA_OAUTH_URL}"


def _extrair_coordenador_meta(item: dict) -> str | None:
    for chave in ("NomeCoordenador", "Coordenador", "NomeEmissorCoordenadorLider", "Lider"):
        valor = item.get(chave)
        if valor:
            return str(valor)
    return None


def _extrair_volume_meta(item: dict) -> float | None:
    vn = item.get("ValorNominal")
    qe = item.get("QuantidadeEmitida")
    if vn and qe:
        try:
            return round(float(vn) * float(qe) / 1_000_000, 2)
        except (ValueError, TypeError):
            pass
    return None


class ANBIMACollector(BaseCollector):
    name = "anbima"

    def __init__(self):
        if not settings.anbima_configurada:
            logger.warning(
                "[ANBIMA] Nenhuma credencial configurada. "
                "Cadastre em: https://developers.anbima.com.br/"
            )
        super().__init__()
        self.base          = settings.ANBIMA_BASE_URL
        self._ativa        = settings.anbima_configurada
        self._token        = settings.anbima_token_ativo
        self._token_expira: Optional[datetime] = None

    # ------------------------------------------------------------------ #
    # Coleta                                                               #
    # ------------------------------------------------------------------ #

    async def collect(
        self,
        data_inicio: Optional[date] = None,
        data_fim: Optional[date] = None,
        **kwargs,
    ) -> Tuple[List[RawOffer], List[RawDocument]]:
        if not self._ativa:
            return [], []

        if not data_fim:
            data_fim = date.today()

        ofertas: List[RawOffer] = []
        for tipo in settings.ANBIMA_PRODUCT_TYPES:
            ofertas.extend(await self._fetch_titulos(tipo, data_fim))

        if not ofertas:
            logger.warning(
                "[ANBIMA] 0 titulos coletados — verifique se a assinatura do plano "
                "inclui acesso aos endpoints de precos (pu-mtm, ettj)"
            )
        logger.info(f"[ANBIMA] {len(ofertas)} titulos coletados")
        return ofertas, []

    async def fetch_curvas(self, data: Optional[date] = None) -> dict:
        if not self._ativa:
            logger.debug("[ANBIMA] Credenciais não configuradas — pulando curvas")
            return {}
        if not data:
            data = date.today()

        curvas = {}
        for indice, chave in [("IPCA", "ntnb"), ("PRE", "di_pre")]:
            resp = await self._get_auth(
                f"{self.base}/feed/precos-indices/v1/curvas/ettj",
                {"Data": data.strftime("%Y-%m-%d"), "Indice": indice},
            )
            if resp:
                curvas[chave] = self._parse_curva(resp)
        return curvas

    # ------------------------------------------------------------------ #
    # OAuth2 — Basic auth + JSON body                                     #
    # ------------------------------------------------------------------ #

    async def _get_token_valido(self) -> str:
        """Retorna token válido, renovando se necessário."""
        if self._token and (
            self._token_expira is None
            or datetime.now() < self._token_expira
        ):
            return self._token

        if settings.ANBIMA_CLIENT_ID and settings.ANBIMA_CLIENT_SECRET:
            token, expira = await self._refresh_oauth2()
            if token:
                self._token = token
                self._token_expira = datetime.now() + timedelta(seconds=expira - settings.ANBIMA_TOKEN_EXPIRY_BUFFER)
                logger.info(f"[ANBIMA] Token renovado (expira em {expira}s)")
                return self._token

        return self._token

    async def _refresh_oauth2(self) -> tuple[str, int]:
        """
        Renovação de token.
        POST https://api.anbima.com.br/oauth/access-token
        Header: Authorization: Basic base64(client_id:client_secret)
        Body:   {"grant_type": "client_credentials"}  (JSON)
        """
        credenciais = base64.b64encode(
            f"{settings.ANBIMA_CLIENT_ID}:{settings.ANBIMA_CLIENT_SECRET}".encode()
        ).decode()

        try:
            async with httpx.AsyncClient(timeout=settings.ANBIMA_TOKEN_TIMEOUT) as client:
                resp = await client.post(
                    TOKEN_ENDPOINT,
                    json={"grant_type": "client_credentials"},
                    headers={
                        "Content-Type":  "application/json",
                        "Authorization": f"Basic {credenciais}",
                        },
                )
                if resp.status_code >= 300:
                    logger.error(
                        f"[ANBIMA] Refresh falhou: HTTP {resp.status_code} — {resp.text[:200]}"
                    )
                    return "", 0
                body = resp.json()
                return body.get("access_token", ""), int(body.get("expires_in", settings.ANBIMA_TOKEN_DEFAULT_EXPIRY))
        except Exception:
            return "", 0

    # ------------------------------------------------------------------ #
    # HTTP autenticado                                                     #
    # ------------------------------------------------------------------ #

    def _auth_headers(self, token: str) -> dict:
        if bool(settings.ANBIMA_CLIENT_ID and settings.ANBIMA_CLIENT_SECRET):
            return {
                "access_token": token,
                "client_id": settings.ANBIMA_CLIENT_ID,
            }
        return {"access-token": token}

    async def _get_auth(self, url: str, params: dict = None) -> dict:
        """GET autenticado com retry automático em 401."""
        token = await self._get_token_valido()
        headers = self._auth_headers(token)

        async with httpx.AsyncClient(timeout=settings.ANBIMA_TIMEOUT, follow_redirects=True) as client:
            for tentativa in range(settings.HTTP_MAX_RETRIES):
                resp = await client.get(url, params=params, headers=headers)
                if resp.status_code == 401 and tentativa == 0:
                    logger.info("[ANBIMA] 401 — forçando refresh de token")
                    self._token_expira = None
                    token = await self._get_token_valido()
                    headers = self._auth_headers(token)
                    continue
                if resp.status_code == 200:
                    return resp.json()
                if resp.status_code == 403:
                    logger.warning(
                        f"[ANBIMA] HTTP 403 em {url} — credencial sem permissao "
                        "para este recurso. Cadastre-se em developers.anbima.com.br"
                    )
                else:
                    logger.warning(f"[ANBIMA] HTTP {resp.status_code} em {url}")
                return {}
        return {}

    # ------------------------------------------------------------------ #
    # Fetchers                                                             #
    # ------------------------------------------------------------------ #

    async def _fetch_titulos(self, tipo: str, data_ref: date) -> List[RawOffer]:
        PRODUTO_MAP = {"Debentures": "debenture", "CRI": "cri", "CRA": "cra", "FII": "fii", "FIP": "fip"}
        produto = PRODUTO_MAP.get(tipo, tipo.lower())
        data = await self._get_auth(
            f"{self.base}/feed/precos-indices/v1/titulos-privados/pu-mtm",
            {"Data": data_ref.strftime("%Y-%m-%d"), "Tipo": tipo},
        )
        ofertas = []
        for item in data.get("Titulos", []):
            meta = dict(item)
            coord = _extrair_coordenador_meta(item) or meta.get("NomeEmissorCoordenadorLider")
            volume = _extrair_volume_meta(item)
            meta["Duration"] = item.get("Duration")
            meta["Convexidade"] = item.get("Convexidade")
            meta["PercentualCDI"] = item.get("PercentualCDI")
            meta["PrazoDias"] = item.get("Prazo")
            meta["ValorNominal"] = item.get("ValorNominal")
            meta["TaxaVenda"] = item.get("TaxaVenda")
            meta["TaxaIndicativa"] = item.get("TaxaIndicativa")
            meta["PU_Manha"] = item.get("PU_Manha") or item.get("PU_manha")
            meta["PU_Tarde"] = item.get("PU_Tarde") or item.get("PU_tarde")
            ofertas.append(RawOffer(
                codigo     = item.get("CodigoSELIC") or item.get("ISIN") or "",
                emissor    = item.get("NomeEmissor", ""),
                produto    = produto,
                indexador  = self._norm_idx(item.get("Indexador", "")),
                taxa_raw   = str(item.get("TaxaCompra", "")),
                vencimento = item.get("DataVencimento", ""),
                rating     = item.get("ClassificacaoRisco"),
                coordenador= coord,
                volume_mm  = volume,
                data_coleta= datetime.now(),
                fonte      = "anbima",
                url_origem = f"{self.base}/feed/precos-indices/v1/titulos-privados/pu-mtm",
                metadata   = meta,
            ))
        return ofertas

    def _norm_idx(self, raw: str) -> str:
        upper = raw.upper().strip()
        for k, v in INDEXADOR_MAP.items():
            if k in upper:
                return v
        return raw.lower()

    def _parse_curva(self, data: dict) -> dict:
        curva = {}
        for item in data.get("Curva", data.get("curva", [])):
            try:
                curva[int(item.get("Vertice") or item.get("prazo"))] = \
                    float(item.get("Taxa") or item.get("taxa"))
            except (TypeError, ValueError):
                pass
        return curva
