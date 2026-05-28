from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime
from typing import List, Optional, Tuple

from playwright.async_api import Page, Response, TimeoutError as PlaywrightTimeoutError, async_playwright

from ..config import settings
from ..models.raw import RawDocument, RawOffer

logger = logging.getLogger(__name__)

PLATAFORMAS = {
    "btg": {"url": "https://www.btgpactual.com/investment-banking", "nome": "BTG Pactual"},
    "xp": {"url": "https://www.xpi.com.br/investimentos/renda-fixa/", "nome": "XP Investimentos"},
    "genial": {"url": "https://www.genialinvestimentos.com.br/renda-fixa", "nome": "Genial"},
}

PALAVRAS_RF = [
    "cdb",
    "lci",
    "lca",
    "cri",
    "cra",
    "debenture",
    "debentures",
    "fii",
    "fundo imobiliario",
    "fundo imobiliário",
    "fiagro",
    "follow-on",
    "follow on",
    "oferta publica",
    "oferta pública",
    "% cdi",
    "ipca",
    "prefixado",
    "selic",
]

SINAIS_OFERTA = [
    "oferta",
    "emiss",
    "subscri",
    "bookbuilding",
    "reserva",
    "prospecto",
    "lamina",
    "lÃ¢mina",
    "encerramento",
    "distribui",
]

SINAIS_CONTEUDO_GENERICO = [
    "o que e",
    "o que Ã©",
    "vale mais a pena",
    "depende do perfil",
    "tipo de investimento",
    "blog",
    "aprenda",
    "educacao financeira",
    "educaÃ§Ã£o financeira",
]

CHROME_ARGS = [
    "--no-sandbox",
    "--disable-setuid-sandbox",
    "--disable-dev-shm-usage",
    "--disable-blink-features=AutomationControlled",
    "--disable-features=IsolateOrigins,site-per-process",
    "--disable-http2",
    "--ignore-certificate-errors",
    "--disable-web-security",
]


class PlatformCollector:
    name = "platforms"

    async def collect_all(self) -> Tuple[List[RawOffer], List[RawDocument]]:
        todas: List[RawOffer] = []

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True, args=CHROME_ARGS)
            context = await browser.new_context(
                viewport={"width": 1280, "height": 900},
                user_agent=(
                    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 (KHTML, like Gecko) "
                    "Chrome/124.0.0.0 Safari/537.36"
                ),
                locale="pt-BR",
                java_script_enabled=True,
                ignore_https_errors=True,
                extra_http_headers={
                    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
                    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                },
            )

            resultados = await asyncio.gather(
                *(self._coletar_plataforma(context, pid, cfg) for pid, cfg in PLATAFORMAS.items()),
                return_exceptions=True,
            )
            for resultado in resultados:
                if isinstance(resultado, Exception):
                    logger.error(f"[Plataformas] Erro inesperado: {resultado}")
                    continue
                todas.extend(resultado)

            await browser.close()

        return todas, []

    async def _coletar_plataforma(self, context, pid: str, cfg: dict) -> List[RawOffer]:
        page = await context.new_page()
        try:
            await page.add_init_script("Object.defineProperty(navigator,'webdriver',{get:()=>undefined})")
            ofertas = await self._coletar(page, pid, cfg)
            logger.info(f"[{cfg['nome']}] {len(ofertas)} ofertas coletadas")
            return ofertas
        except Exception as e:
            logger.error(f"[{cfg['nome']}] Erro: {e}")
            return []
        finally:
            try:
                await page.close()
            except Exception:
                pass

    async def _coletar(self, page: Page, pid: str, cfg: dict) -> List[RawOffer]:
        api_data: list = []
        response_tasks: set[asyncio.Task] = set()

        async def capturar(response: Response):
            ct = response.headers.get("content-type", "")
            if "json" not in ct or response.status != 200:
                return
            try:
                body = await response.json()
                if self._parece_produtos(body):
                    api_data.append(body)
            except Exception:
                pass

        def agendar_captura(response: Response):
            task = asyncio.create_task(capturar(response))
            response_tasks.add(task)
            task.add_done_callback(response_tasks.discard)

        page.on("response", agendar_captura)

        try:
            await page.goto(cfg["url"], wait_until="domcontentloaded", timeout=settings.REQUEST_TIMEOUT * 1000)
            await page.wait_for_timeout(3_000)
            if response_tasks:
                await asyncio.gather(*list(response_tasks), return_exceptions=True)
        except PlaywrightTimeoutError as e:
            logger.info(
                "[%s] Pagina nao carregou no timeout; seguindo sem ofertas desta plataforma. Jina roda como fallback paralelo: %s",
                cfg["nome"],
                e,
            )
            return []
        except Exception as e:
            logger.warning(f"[{cfg['nome']}] Pagina nao carregou: {e}")
            return []
        finally:
            try:
                page.remove_listener("response", agendar_captura)
            except Exception:
                pass
            for task in list(response_tasks):
                if not task.done():
                    task.cancel()
            if response_tasks:
                await asyncio.gather(*list(response_tasks), return_exceptions=True)

        ofertas = []
        for body in api_data:
            ofertas.extend(self._parse_api(body, cfg["nome"], pid))

        if not ofertas:
            ofertas = await self._parse_html(page, cfg["nome"], pid)

        return ofertas

    def _parse_api(self, data: dict, nome: str, fonte: str) -> List[RawOffer]:
        items = (
            data.get("data")
            or data.get("products")
            or data.get("items")
            or data.get("results")
            or (data if isinstance(data, list) else [])
        )
        ofertas = []
        for item in (items if isinstance(items, list) else []):
            if not isinstance(item, dict):
                continue
            o = self._dict_to_offer(item, nome, fonte)
            if o:
                ofertas.append(o)
        return ofertas

    def _dict_to_offer(self, item: dict, coordenador: str, fonte: str) -> Optional[RawOffer]:
        texto = json.dumps(item).lower()
        produto = self._prod(texto)
        if produto not in {"cdb", "lci", "lca", "cri", "cra", "debenture", "fii"}:
            return None
        taxa_raw = str(item.get("rate") or item.get("taxa") or item.get("yield") or "")
        if not self._parece_oferta(texto, bool(taxa_raw or item.get("isin") or item.get("code") or item.get("codigo"))):
            return None
        return RawOffer(
            codigo=item.get("isin") or item.get("code") or item.get("codigo") or "",
            emissor=item.get("issuer") or item.get("emissor") or item.get("bank") or "",
            produto=produto,
            indexador=self._idx(texto),
            taxa_raw=taxa_raw,
            vencimento=str(item.get("maturity") or item.get("vencimento") or ""),
            rating=item.get("rating"),
            coordenador=coordenador,
            volume_mm=None,
            data_coleta=datetime.now(),
            fonte=f"{fonte}_api",
            url_origem=PLATAFORMAS.get(fonte, {}).get("url"),
            metadata=item,
        )

    async def _parse_html(self, page: Page, coordenador: str, fonte: str) -> List[RawOffer]:
        import re

        ofertas = []
        seletores = [
            "[data-testid='product-card']",
            "[class*='product-card']",
            "[class*='offer-card']",
            "[class*='card-produto']",
            "article",
        ]
        for sel in seletores:
            try:
                items = await page.query_selector_all(sel)
                if not items:
                    continue
                for el in items:
                    texto = await el.inner_text()
                    if not any(p in texto.lower() for p in PALAVRAS_RF):
                        continue
                    m = re.search(r"(\d+[,.]?\d*\s*%|\d+[,.]?\d*\s*[x]\s*CDI)", texto, flags=re.IGNORECASE)
                    taxa = m.group(0) if m else ""
                    if not self._parece_oferta(texto.lower(), bool(taxa)):
                        continue
                    ofertas.append(
                        RawOffer(
                            codigo="",
                            emissor="",
                            produto=self._prod(texto.lower()),
                            indexador=self._idx(texto.lower()),
                            taxa_raw=taxa,
                            vencimento="",
                            rating=None,
                            coordenador=coordenador,
                            volume_mm=None,
                            data_coleta=datetime.now(),
                            fonte=f"{fonte}_html",
                            url_origem=page.url,
                            metadata={"texto": texto[:400]},
                        )
                    )
                if ofertas:
                    break
            except Exception:
                continue
        return ofertas

    def _parece_produtos(self, data) -> bool:
        if isinstance(data, list) and data and isinstance(data[0], dict):
            return any(k in data[0] for k in ["isin", "taxa", "rate", "yield", "produto"])
        if isinstance(data, dict):
            for k in ["data", "products", "items", "results"]:
                v = data.get(k)
                if isinstance(v, list) and v:
                    return True
        return False

    def _prod(self, t: str) -> str:
        if "cdb" in t:
            return "cdb"
        if "lci" in t:
            return "lci"
        if "lca" in t:
            return "lca"
        if "cri" in t:
            return "cri"
        if "cra" in t:
            return "cra"
        if "debenture" in t or "debentures" in t:
            return "debenture"
        if "fii" in t or "fundo imobiliario" in t or "fundo imobiliário" in t or "fiagro" in t:
            return "fii"
        return "outro"

    def _idx(self, t: str) -> str:
        t = t.upper()
        if "IPCA" in t:
            return "ipca+"
        if "CDI" in t or " DI" in t:
            return "cdi+"
        if "SELIC" in t:
            return "selic+"
        if "IGP" in t:
            return "igpm+"
        if "%" in t:
            return "pre"
        return ""

    def _parece_oferta(self, texto_lower: str, tem_taxa_ou_id: bool) -> bool:
        if any(s in texto_lower for s in SINAIS_CONTEUDO_GENERICO):
            return False
        tem_sinal_oferta = any(s in texto_lower for s in SINAIS_OFERTA)
        return bool(tem_taxa_ou_id or tem_sinal_oferta)
