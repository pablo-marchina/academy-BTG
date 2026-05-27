from __future__ import annotations

import logging
import re
import unicodedata
from datetime import datetime
from typing import List, Tuple

import httpx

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
    "fiagro",
    "fundo imobili",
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
    "encerramento",
    "distribui",
]

SINAIS_CONTEUDO_GENERICO = [
    "o que e",
    "vale mais a pena",
    "depende do perfil",
    "tipo de investimento",
    "blog",
    "aprenda",
    "educacao financeira",
]

RE_TAXA = re.compile(
    r"((?:CDI|IPCA|SELIC|IGP-?M|PRE)\s*(?:\+|mais)?\s*\d+[,.]?\d*\s*%?\s*(?:a\.a\.)?"
    r"|\d+[,.]?\d*\s*%\s*(?:do\s*)?(?:CDI|DI|IPCA|SELIC)?\s*(?:a\.a\.)?)",
    re.IGNORECASE,
)
RE_INDEXADOR = re.compile(r"(CDI|IPCA|SELIC|IGPM|PRE)\s*[+]?\s*", re.IGNORECASE)
RE_IDENTIFICADOR = re.compile(r"\bBR[A-Z0-9]{10}\b|[A-Z]{4}11\b", re.IGNORECASE)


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
        for linha in texto.split("\n"):
            linha_lower = self._normalizar(linha)
            if not any(p in linha_lower for p in PALAVRAS_RF):
                continue
            produto = self._prod(linha_lower)
            if not produto:
                continue
            taxa_m = RE_TAXA.search(linha)
            if not self._parece_oferta(linha_lower, bool(taxa_m)):
                continue
            idx_m = RE_INDEXADOR.search(linha)
            ofertas.append(
                RawOffer(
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
                    metadata={"texto": linha[:400], "materializacao": "jina_reader_linha_filtrada"},
                )
            )
        return ofertas

    def _parece_oferta(self, linha_lower: str, tem_taxa: bool) -> bool:
        if any(s in linha_lower for s in SINAIS_CONTEUDO_GENERICO):
            return False
        tem_sinal_oferta = any(s in linha_lower for s in SINAIS_OFERTA)
        tem_identificador = bool(RE_IDENTIFICADOR.search(linha_lower))
        return bool(tem_taxa or tem_sinal_oferta or tem_identificador)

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
        if "fii" in t or "fundo imobili" in t:
            return "fii"
        if "fiagro" in t:
            return "fiagro"
        return ""

    @staticmethod
    def _normalizar(texto: str) -> str:
        try:
            texto = texto.encode("latin1").decode("utf-8")
        except UnicodeError:
            pass
        texto = unicodedata.normalize("NFKD", texto.lower())
        return "".join(ch for ch in texto if not unicodedata.combining(ch))
