from __future__ import annotations

import logging
import re
from datetime import datetime
from typing import List, Optional, Tuple

import httpx

from ..models.raw import RawDocument, RawOffer

logger = logging.getLogger(__name__)

PLATAFORMAS = {
    "btg":    {"url": "https://www.btgpactual.com/investment-banking",    "nome": "BTG Pactual"},
    "xp":     {"url": "https://www.xpi.com.br/investimentos/renda-fixa/", "nome": "XP Investimentos"},
    "genial": {"url": "https://www.genialinvestimentos.com.br/renda-fixa", "nome": "Genial"},
}

PALAVRAS_RF = ["cdb","lci","lca","cri","cra","debênture","debenture","% cdi","ipca","prefixado","selic"]

RE_TAXA = re.compile(r"(\d+[,.]?\d*\s*%\s*(a\.a\.)?)", re.IGNORECASE)
RE_INDEXADOR = re.compile(r"(CDI|IPCA|SELIC|IGPM|PRÉ|PRE)\s*[+]?\s*", re.IGNORECASE)


class JinaScraper:
    name = "jina"

    async def collect_all(self) -> Tuple[List[RawOffer], List[RawDocument]]:
        todas: List[RawOffer] = []

        async with httpx.AsyncClient(timeout=30) as client:
            for pid, cfg in PLATAFORMAS.items():
                try:
                    url_jina = f"https://r.jina.ai/{cfg['url']}"
                    resp = await client.get(url_jina, headers={"Accept": "text/plain"})
                    if resp.status_code != 200:
                        logger.warning(f"[Jina/{cfg['nome']}] HTTP {resp.status_code}")
                        continue
                    ofertas = self._parse_markdown(resp.text, cfg["nome"], pid)
                    todas.extend(ofertas)
                    logger.info(f"[Jina/{cfg['nome']}] {len(ofertas)} ofertas")
                except Exception as e:
                    logger.warning(f"[Jina/{cfg['nome']}] Erro: {e}")

        return todas, []

    def _parse_markdown(self, texto: str, nome: str, fonte: str) -> List[RawOffer]:
        ofertas = []
        linhas = texto.split("\n")
        for linha in linhas:
            linha_lower = linha.lower()
            if not any(p in linha_lower for p in PALAVRAS_RF):
                continue
            produto = self._prod(linha_lower)
            if not produto:
                continue
            taxa_m = RE_TAXA.search(linha)
            idx_m = RE_INDEXADOR.search(linha_lower)
            ofertas.append(RawOffer(
                codigo="",
                emissor="",
                produto=produto,
                indexador=idx_m.group(0).strip() if idx_m else "",
                taxa_raw=taxa_m.group(0) if taxa_m else "",
                vencimento="",
                rating=None,
                coordenador=nome,
                volume_mm=None,
                data_coleta=datetime.now(),
                fonte=f"{fonte}_jina",
                url_origem=PLATAFORMAS.get(fonte, {}).get("url", ""),
                metadata={"texto": linha[:400]},
            ))
        return ofertas

    def _prod(self, t: str) -> str:
        if "cdb" in t:                              return "cdb"
        if "lci" in t:                              return "lci"
        if "lca" in t:                              return "lca"
        if "cri" in t:                              return "cri"
        if "cra" in t:                              return "cra"
        if "debênture" in t or "debenture" in t:   return "debenture"
        if "fii" in t:                              return "fii"
        return ""
