"""
Pipeline de coleta.
Orquestra a execução paralela de todos os coletores via asyncio.gather.
Retorna (ofertas, documentos, macro_context) consolidados e deduplicados.
"""
import asyncio
import logging
from datetime import date, timedelta
from typing import Dict, List, Tuple

from ..analytics.produto_map import normalizar_produto as _normalizar_produto_central
from ..config import settings
from ..models.raw import RawDocument, RawOffer
from .anbima import ANBIMACollector
from .bcb_collector import BCBCollector
from .calendar_br import eh_dia_util
from .cvm import CVMCollector
from .cvm_oferta import coletar_ofertas_cvm
from .cvm_sre import CVMSRECollector
from .demo import coletar_demo_fii
from .fii_indicadores import (
    carregar_indicadores_fii,
    coletar_indicadores_fii_fontes_oficiais,
    enriquecer_ofertas_fii,
    mesclar_indicadores_fii,
)
from .jina_scraper import JinaScraper
from .platforms import PlatformCollector

logger = logging.getLogger(__name__)

# Prioridade de fonte para deduplicação (menor = mais confiável)
PRIORIDADE_FONTE = {
    "anbima":      1,
    "cvm":         2,
    "cvm_oferta":  2,
    "cvm_resolucao160": 2,
    "cvm_sre":         1,
    "btg_api":     3,
    "xp_api":      3,
    "genial_api":  3,
    "btg_html":    4,
    "xp_html":     4,
    "genial_html": 4,
    "btg_jina":    3,
    "xp_jina":     3,
    "genial_jina": 3,
    "whatsapp":    5,
}


class CollectionPipeline:
    """
    Orquestra a coleta paralela de todos os coletores.
    Ponto de entrada do sistema de inteligência.
    """

    def __init__(self):
        self.anbima    = ANBIMACollector()
        self.bcb       = BCBCollector()
        self.cvm       = CVMCollector()
        self.cvm_sre   = CVMSRECollector()
        self.platforms = PlatformCollector()
        self.jina = JinaScraper()

    async def run(
        self,
        data_inicio: date = None,
        data_fim: date = None,
        baixar_pdfs: bool = True,
        demo: bool = False,
    ) -> Tuple[List[RawOffer], List[RawDocument], Dict]:
        """
        Executa pipeline completo de coleta em paralelo.

        Returns:
            ofertas:        lista de RawOffer deduplicada
            documentos:     lista de RawDocument (PDFs baixados se baixar_pdfs=True)
            macro_context:  dict com SELIC, IPCA, Focus, curva DI, regime
        """
        if not data_inicio:
            data_inicio = date.today() - timedelta(days=settings.DATE_LOOKBACK_DAYS)
        if not data_fim:
            data_fim = date.today()

        if demo:
            logger.info("[Pipeline] Modo demo FII ativo — sem chamadas externas")
            return coletar_demo_fii()

        if not eh_dia_util(data_fim):
            logger.info(f"[Pipeline] {data_fim} nao eh dia util — coleta pode ser limitada")

        logger.info(
            f"[Pipeline] Iniciando coleta paralela: "
            f"{data_inicio.isoformat()} → {data_fim.isoformat()}"
        )

        # ---------------------------------------------------------- #
        # Execução paralela                                            #
        # ---------------------------------------------------------- #
        resultados = await asyncio.gather(
            self._run_anbima(data_inicio, data_fim),
            self._run_cvm(data_inicio),
            self._run_cvm_oferta(data_inicio),
            self._run_cvm_sre(data_inicio),
            self._run_platforms(),
            self._run_jina(),
            self._run_macro(data_inicio, data_fim),
            return_exceptions=True,
        )

        fontes = ["anbima", "cvm_ipe", "cvm_oferta", "cvm_sre", "platforms", "jina", "macro"]

        # ---------------------------------------------------------- #
        # Consolidação                                                 #
        # ---------------------------------------------------------- #
        todas_ofertas:   List[RawOffer]    = []
        todos_docs:      List[RawDocument] = []
        macro_context:   Dict              = {}
        erros:           List[str]         = []

        for fonte, resultado in zip(fontes, resultados):
            if isinstance(resultado, Exception):
                erros.append(f"{fonte}: {resultado}")
                logger.error(f"[Pipeline] Falha em '{fonte}': {resultado}")
                continue

            if fonte == "macro":
                macro_context = resultado
            else:
                ofertas, docs = resultado
                todas_ofertas.extend(ofertas)
                todos_docs.extend(docs)

        # ---------------------------------------------------------- #
        # Download de PDFs (sequential com semaphore para não sobrecarregar)
        # ---------------------------------------------------------- #
        if baixar_pdfs and todos_docs:
            logger.info(f"[Pipeline] Baixando {len(todos_docs)} PDFs disponiveis...")
            async with self.cvm:
                todos_docs = await self.cvm.download_todos(todos_docs, max_concurrent=3)
            todos_docs = [d for d in todos_docs if d.get("caminho_local")]

        # ---------------------------------------------------------- #
        # Deduplicação                                                 #
        # ---------------------------------------------------------- #
        todas_ofertas = self._deduplicar(todas_ofertas)

        todas_ofertas = self._normalizar_produtos(todas_ofertas)
        todas_ofertas = await self._enriquecer_fiis(todas_ofertas)

        logger.info(
            f"[Pipeline] Concluído: {len(todas_ofertas)} ofertas únicas, "
            f"{len(todos_docs)} PDFs, {len(erros)} erros"
        )

        if erros:
            logger.warning(f"[Pipeline] Erros: {erros}")

        return todas_ofertas, todos_docs, macro_context

    # ------------------------------------------------------------------ #
    # Runners individuais com tratamento de contexto                      #
    # ------------------------------------------------------------------ #

    async def _run_anbima(self, data_inicio: date, data_fim: date):
        async with self.anbima:
            return await self.anbima.collect(
                data_inicio=data_inicio,
                data_fim=data_fim,
            )

    async def _run_cvm(self, data_inicio: date):
        return await self.cvm.collect(data_inicio=data_inicio)

    async def _run_cvm_oferta(self, data_inicio: date):
        return await coletar_ofertas_cvm(data_inicio)

    async def _run_cvm_sre(self, data_inicio: date):
        return await self.cvm_sre.collect(data_inicio=data_inicio)

    async def _run_platforms(self):
        return await self.platforms.collect_all()

    async def _run_jina(self):
        return await self.jina.collect_all()

    async def _run_macro(self, data_inicio: date, data_fim: date):
        return await self.bcb.collect_macro(
            data_inicio=data_inicio,
            data_fim=data_fim,
        )

    # ------------------------------------------------------------------ #
    # Deduplicação                                                         #
    # ------------------------------------------------------------------ #

    def _deduplicar(self, ofertas: List[RawOffer]) -> List[RawOffer]:
        """
        Remove duplicatas mantendo a oferta da fonte mais confiável.
        Ofertas sem ISIN são mantidas separadamente (ainda não confirmadas).
        """
        com_codigo:  Dict[str, RawOffer] = {}
        sem_codigo:  List[RawOffer]      = []

        for oferta in ofertas:
            codigo = (oferta.get("codigo") or "").strip()

            if not codigo:
                sem_codigo.append(oferta)
                continue

            if codigo not in com_codigo:
                com_codigo[codigo] = oferta
            else:
                # Mantém a oferta da fonte mais confiável
                p_nova   = PRIORIDADE_FONTE.get(oferta["fonte"], 99)
                p_atual  = PRIORIDADE_FONTE.get(com_codigo[codigo]["fonte"], 99)
                if p_nova < p_atual:
                    com_codigo[codigo] = oferta

        resultado = list(com_codigo.values()) + sem_codigo

        logger.debug(
            f"[Dedup] {len(ofertas)} → {len(resultado)} "
            f"({len(com_codigo)} com ISIN, {len(sem_codigo)} sem ISIN)"
        )
        return resultado

    # ------------------------------------------------------------------ #
    # Coleta de curvas ANBIMA (chamada separada para normalização)        #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _normalizar_produtos(ofertas: List[RawOffer]) -> List[RawOffer]:
        for o in ofertas:
            o["produto"] = _normalizar_produto_central(o.get("produto", ""))
        return ofertas

    @staticmethod
    async def _enriquecer_fiis(ofertas: List[RawOffer]) -> List[RawOffer]:
        indicadores = {}
        tickers = [
            str((o.metadata or {}).get("ticker") or o.codigo or o.emissor or "")
            for o in ofertas
            if str(o.produto or "").lower() == "fii" or (o.metadata or {}).get("ticker") or o.codigo
        ]
        try:
            indicadores.update(
                await coletar_indicadores_fii_fontes_oficiais(
                    tickers,
                )
            )
        except Exception as e:
            logger.warning("[Pipeline] Fontes oficiais FII indisponiveis: %s", e)

        if not settings.FII_INDICADORES_PATH:
            return enriquecer_ofertas_fii(ofertas, indicadores) if indicadores else ofertas

        for ticker, indicador_local in carregar_indicadores_fii(settings.FII_INDICADORES_PATH).items():
            indicadores[ticker] = mesclar_indicadores_fii(indicador_local, indicadores.get(ticker))
        if not indicadores:
            return ofertas

        logger.info("[Pipeline] Enriquecendo FIIs com %s indicadores", len(indicadores))
        return enriquecer_ofertas_fii(ofertas, indicadores)

    async def fetch_curvas(self) -> dict:
        """Busca curvas de referência ANBIMA (DI x PRÉ e NTN-B/ETTJ)."""
        async with self.anbima:
            return await self.anbima.fetch_curvas()
