"""
Pipeline de coleta.
Orquestra a execução paralela de todos os coletores via asyncio.gather.
Retorna (ofertas, documentos, macro_context) consolidados e deduplicados.
"""
import asyncio
import logging
import re
from dataclasses import asdict
from datetime import date, timedelta
from typing import Dict, List, Tuple

from ..analytics.consolidacao import consolidar_oferta, mesclar_ofertas
from ..analytics.produto_map import normalizar_produto as _normalizar_produto_central
from ..config import settings
from ..models.raw import RawDocument, RawOffer
from .anbima import ANBIMACollector
from .anbima_secundario import obter_taxas_secundario
from .bcb_collector import BCBCollector
from .brapi import cotar_ibovespa, cotar_ticker
from .calendar_br import eh_dia_util
from .cnpj_publico import coletar_cnpjs_publicos, enriquecer_ofertas_com_cnpj_publico
from .cvm import CVMCollector
from .cvm_dfp import coletar_dfp_emissores
from .cvm_fii_cadastro import coletar_cadastro_fii_por_nomes, enriquecer_ofertas_com_cadastro_fii
from .cvm_oferta import coletar_ofertas_cvm
from .cvm_sre import CVMSRECollector
from .fii_indicadores import (
    carregar_indicadores_fii,
    coletar_indicadores_fii_fontes_oficiais,
    enriquecer_ofertas_fii,
    mesclar_indicadores_fii,
)
from .fundamentus import coletar_fii_lote
from .jina_scraper import JinaScraper
from .platforms import PlatformCollector
from .rating_agencies import RatingAgencyCollector
from .ri_empresas import RICollector
from .securitizadoras import SecuritizadoraCollector
from .source_catalog import source_category, source_rank
from .tesouro import coletar_curva_tesouro
from .yahoo_finance import coletar_yahoo_fii

logger = logging.getLogger(__name__)

# Prioridade de fonte para deduplicação (menor = mais confiável)
PRIORIDADE_FONTE = {
    "anbima": source_rank("anbima"),
    "cvm": source_rank("cvm"),
    "cvm_oferta": source_rank("cvm_oferta"),
    "cvm_resolucao160": source_rank("cvm_resolucao160"),
    "cvm_sre": source_rank("cvm_sre"),
    "btg_api": 100,
    "xp_api": 100,
    "genial_api": 100,
    "btg_html": 120,
    "xp_html": 120,
    "genial_html": 120,
    "btg_jina": source_rank("btg_jina"),
    "xp_jina": source_rank("xp_jina"),
    "genial_jina": source_rank("genial_jina"),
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
        self.securitizadoras = SecuritizadoraCollector()
        self.ri = RICollector()
        self.ratings = RatingAgencyCollector()
        self.last_expansion_report: Dict = {}
        self.last_enrichment_counts: Dict[str, int] = {}

    async def run(
        self,
        data_inicio: date = None,
        data_fim: date = None,
        baixar_pdfs: bool = True,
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
            self._run_complementares(),
            self._run_macro(data_inicio, data_fim),
            return_exceptions=True,
        )

        fontes = ["anbima", "cvm_ipe", "cvm_oferta", "cvm_sre", "platforms", "jina", "complementares", "macro"]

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
        todas_ofertas = [consolidar_oferta(o) for o in todas_ofertas]
        todas_ofertas = self._deduplicar(todas_ofertas)

        todas_ofertas = self._normalizar_produtos(todas_ofertas)
        todas_ofertas = await self._enriquecer_cadastro_fii(todas_ofertas)
        todas_ofertas = await self._enriquecer_cnpj_publico(todas_ofertas)
        todas_ofertas = await self._enriquecer_dfp_emissores(todas_ofertas)
        todas_ofertas = await self._enriquecer_fiis(todas_ofertas)
        self.last_expansion_report = self._relatorio_expansao(
            todas_ofertas,
            todos_docs,
            erros,
            self.last_enrichment_counts,
        )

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

    async def _run_complementares(self):
        resultados = await asyncio.gather(
            self.securitizadoras.collect(),
            self.ri.collect(),
            self.ratings.collect(),
            return_exceptions=True,
        )
        ofertas: List[RawOffer] = []
        docs: List[RawDocument] = []
        for nome, resultado in zip(["securitizadoras", "ri_empresas", "rating_agencies"], resultados):
            if isinstance(resultado, Exception):
                logger.warning("[Complementar/%s] Falha: %s", nome, resultado)
                continue
            if nome == "securitizadoras":
                ofertas.extend(self._ofertas_securitizadoras(resultado))
            else:
                logger.info("[Complementar/%s] %s evidencias candidatas nao materializadas", nome, len(resultado))
        return ofertas, docs

    async def _run_enriquecimento_mercado(self):
        indicadores = {}
        try:
            from asyncio import to_thread
            dados = await to_thread(cotar_ibovespa)
            if dados:
                indicadores["ibovespa"] = dados
        except Exception as e:
            logger.warning("[Mercado] Brapi ibovespa indisponivel: %s", e)
        try:
            dados_fii = coletar_fii_lote(["KNRI11", "HGLG11", "XPLG11"])
            if dados_fii:
                indicadores["fundamentus_fiis"] = dados_fii
        except Exception as e:
            logger.warning("[Mercado] Fundamentus indisponivel: %s", e)
        try:
            cota_yahoo = await coletar_yahoo_fii(["KNRI11", "HGLG11", "XPLG11"])
            if cota_yahoo:
                indicadores["yahoo_fiis"] = {t: q.__dict__ for t, q in cota_yahoo.items()}
        except Exception as e:
            logger.warning("[Mercado] Yahoo Finance indisponivel: %s", e)
        return indicadores

    async def _run_macro(self, data_inicio: date, data_fim: date):
        macro = await self.bcb.collect_macro(
            data_inicio=data_inicio,
            data_fim=data_fim,
        )
        try:
            curvas_tesouro = coletar_curva_tesouro()
            if curvas_tesouro:
                macro["curva_tesouro"] = curvas_tesouro
        except Exception as e:
            logger.warning("[Macro] Curva Tesouro indisponivel: %s", e)
        try:
            taxas_secundario = obter_taxas_secundario("cri")
            if taxas_secundario:
                macro["taxas_secundario_cri"] = taxas_secundario[:10]
        except Exception as e:
            logger.warning("[Macro] Taxas secundario ANBIMA indisponiveis: %s", e)
        try:
            taxas_secundario_deb = obter_taxas_secundario("debenture")
            if taxas_secundario_deb:
                macro["taxas_secundario_deb"] = taxas_secundario_deb[:10]
        except Exception as e:
            logger.warning("[Macro] Taxas debenture ANBIMA indisponiveis: %s", e)
        return macro

    # ------------------------------------------------------------------ #
    # Deduplicação                                                         #
    # ------------------------------------------------------------------ #

    def _deduplicar(self, ofertas: List[RawOffer]) -> List[RawOffer]:
        """
        Mescla duplicatas preservando campos, candidatos e payloads brutos.
        Ofertas sem ISIN são mantidas separadamente (ainda não confirmadas).
        """
        com_codigo:  Dict[str, RawOffer] = {}
        sem_codigo:  List[RawOffer]      = []

        for oferta in ofertas:
            oferta = consolidar_oferta(oferta)
            codigo = (oferta.get("codigo") or "").strip()

            if not codigo:
                sem_codigo.append(oferta)
                continue

            if codigo not in com_codigo:
                com_codigo[codigo] = oferta
            else:
                com_codigo[codigo] = mesclar_ofertas(com_codigo[codigo], oferta)

        resultado = list(com_codigo.values()) + sem_codigo

        logger.debug(
            f"[Dedup] {len(ofertas)} → {len(resultado)} "
            f"({len(com_codigo)} com ISIN, {len(sem_codigo)} sem ISIN)"
        )
        return resultado

    @staticmethod
    def _ofertas_securitizadoras(candidatas: List[Dict[str, object]]) -> List[RawOffer]:
        ofertas = []
        for item in candidatas:
            produto = _normalizar_produto_central(str(item.get("produto") or ""))
            if produto not in {"cri", "cra", "debenture", "fii", "fip"}:
                continue
            evidencia = (item.get("metadata") or {}).get("texto") if isinstance(item.get("metadata"), dict) else ""
            if not evidencia or not (item.get("emissor") or item.get("taxa_raw") or item.get("indexador")):
                continue
            fonte = str(item.get("fonte") or "securitizadoras")
            metadata = dict(item.get("metadata") or {})
            metadata.update(
                {
                    "categoria_fonte": source_category(fonte),
                    "source_rank": source_rank(fonte),
                    "evidencia_publica": evidencia,
                    "materializacao": "fonte_complementar_publica",
                }
            )
            ofertas.append(
                RawOffer(
                    fonte=fonte,
                    produto=produto,
                    emissor=str(item.get("emissor") or ""),
                    indexador=str(item.get("indexador") or "").upper().replace("+", ""),
                    taxa_raw=str(item.get("taxa_raw") or ""),
                    data_coleta=item.get("data_coleta"),
                    url_origem=str(metadata.get("url") or ""),
                    metadata=metadata,
                )
            )
        return ofertas

    @staticmethod
    def _relatorio_expansao(
        ofertas: List[RawOffer],
        docs: List[RawDocument],
        erros: List[str],
        enriquecimentos: Dict[str, int] | None = None,
    ) -> Dict:
        por_fonte: Dict[str, int] = {}
        por_categoria: Dict[str, int] = {}
        docs_por_fonte: Dict[str, int] = {}
        campos_por_fonte: Dict[str, Dict[str, int]] = {}
        for oferta in ofertas:
            fonte = str(oferta.fonte or "desconhecida")
            por_fonte[fonte] = por_fonte.get(fonte, 0) + 1
            categoria = source_category(fonte)
            por_categoria[categoria] = por_categoria.get(categoria, 0) + 1
            campos = campos_por_fonte.setdefault(fonte, {})
            for campo in ["emissor", "produto", "indexador", "taxa_raw", "vencimento", "rating", "coordenador", "volume_mm"]:
                if getattr(oferta, campo, None) not in (None, "", [], {}):
                    campos[campo] = campos.get(campo, 0) + 1
            metadata = oferta.metadata if isinstance(oferta.metadata, dict) else {}
            for fonte_campo in (metadata.get("fontes_indicadores_fii") or {}).values():
                fonte_campo = str(fonte_campo or "desconhecida")
                por_fonte[fonte_campo] = por_fonte.get(fonte_campo, 0) + 1
                categoria_campo = source_category(fonte_campo)
                por_categoria[categoria_campo] = por_categoria.get(categoria_campo, 0) + 1
        for doc in docs:
            fonte_doc = str(doc.fonte or "desconhecida")
            if fonte_doc == "cvm":
                fonte_doc = "cvm_ipe"
            docs_por_fonte[fonte_doc] = docs_por_fonte.get(fonte_doc, 0) + 1
        return {
            "ofertas_por_fonte": dict(sorted(por_fonte.items())),
            "ofertas_por_categoria": dict(sorted(por_categoria.items())),
            "campos_preenchidos_por_fonte": campos_por_fonte,
            "documentos_por_fonte": dict(sorted(docs_por_fonte.items())),
            "documentos_coletados": len(docs),
            "enriquecimentos": dict(sorted((enriquecimentos or {}).items())),
            "fontes_com_erro": erros,
        }

    # ------------------------------------------------------------------ #
    # Coleta de curvas ANBIMA (chamada separada para normalização)        #
    # ------------------------------------------------------------------ #

    @staticmethod
    def _normalizar_produtos(ofertas: List[RawOffer]) -> List[RawOffer]:
        for o in ofertas:
            o["produto"] = _normalizar_produto_central(o.get("produto", ""))
        return ofertas

    @staticmethod
    async def _enriquecer_cadastro_fii(ofertas: List[RawOffer]) -> List[RawOffer]:
        nomes = [
            o.emissor
            for o in ofertas
            if str(o.produto or "").lower() in {"fii", "cotas_de_fii"} and o.emissor
        ]
        if not nomes:
            return ofertas
        try:
            cadastros = await coletar_cadastro_fii_por_nomes(nomes)
        except Exception as e:
            logger.warning("[Pipeline] Cadastro CVM FII indisponivel: %s", e)
            return ofertas
        if not cadastros:
            return ofertas
        logger.info("[Pipeline] Enriquecendo FIIs com %s cadastros CVM", len(cadastros))
        return enriquecer_ofertas_com_cadastro_fii(ofertas, cadastros)

    @staticmethod
    async def _enriquecer_cnpj_publico(ofertas: List[RawOffer]) -> List[RawOffer]:
        cnpjs = [
            (o.metadata or {}).get("cnpj") or (o.metadata or {}).get("cnpj_emissor") or (o.metadata or {}).get("cnpj_fundo")
            for o in ofertas
        ]
        try:
            cadastros = await coletar_cnpjs_publicos(cnpjs)
        except Exception as e:
            logger.warning("[Pipeline] Cadastro publico CNPJ indisponivel: %s", e)
            return ofertas
        if not cadastros:
            return ofertas
        logger.info("[Pipeline] Enriquecendo ofertas com %s CNPJs publicos", len(cadastros))
        return enriquecer_ofertas_com_cnpj_publico(ofertas, cadastros)

    async def _enriquecer_dfp_emissores(self, ofertas: List[RawOffer]) -> List[RawOffer]:
        cnpjs = sorted({
            _normalizar_cnpj(
                (o.metadata or {}).get("cnpj_emissor")
                or (o.metadata or {}).get("cnpj")
                or getattr(o, "cnpj_emissor", None)
                or getattr(o, "cnpj", None)
            )
            for o in ofertas
        } - {""})
        if not cnpjs:
            self.last_enrichment_counts["cvm_dfp_emissores"] = 0
            return ofertas
        try:
            indicadores = await coletar_dfp_emissores(cnpjs=cnpjs)
        except Exception as e:
            logger.warning("[Pipeline] CVM DFP indisponivel: %s", e)
            self.last_enrichment_counts["cvm_dfp_emissores"] = 0
            return ofertas
        if not indicadores:
            self.last_enrichment_counts["cvm_dfp_emissores"] = 0
            return ofertas

        atualizadas = 0
        for oferta in ofertas:
            metadata = dict(oferta.metadata or {})
            cnpj = _normalizar_cnpj(
                metadata.get("cnpj_emissor")
                or metadata.get("cnpj")
                or getattr(oferta, "cnpj_emissor", None)
                or getattr(oferta, "cnpj", None)
            )
            indicador = indicadores.get(cnpj)
            if not indicador:
                continue
            dados = _indicador_emissor_dict(indicador)
            extras = dict(metadata.get("dados_extras") or {})
            extras["cvm_dfp"] = dados
            metadata["dados_extras"] = extras
            campo_fontes = dict(metadata.get("campo_fontes") or {})
            for campo, valor in dados.items():
                if valor not in (None, "", [], {}):
                    campo_fontes.setdefault(campo, {"fonte": "cvm_dfp", "source_rank": source_rank("cvm_dfp")})
            metadata["campo_fontes"] = campo_fontes
            oferta.metadata = metadata
            atualizadas += 1
        self.last_enrichment_counts["cvm_dfp_emissores"] = atualizadas
        if atualizadas:
            logger.info("[Pipeline] Enriquecendo %s ofertas com CVM DFP", atualizadas)
        return ofertas

    async def _enriquecer_fiis(self, ofertas: List[RawOffer]) -> List[RawOffer]:
        indicadores = {}
        tickers = [
            str((o.metadata or {}).get("ticker") or "")
            for o in ofertas
            if (o.metadata or {}).get("ticker")
        ]
        try:
            indicadores.update(
                await coletar_indicadores_fii_fontes_oficiais(
                    tickers,
                )
            )
        except Exception as e:
            logger.warning("[Pipeline] Fontes oficiais FII indisponiveis: %s", e)

        try:
            tickers_yahoo = sorted({t.upper() for t in tickers if t})
            yahoo = await coletar_yahoo_fii(tickers_yahoo)
            if yahoo:
                self.last_enrichment_counts["yahoo_finance_fiis"] = len(yahoo)
                _mesclar_yahoo_em_indicadores(indicadores, yahoo)
            else:
                self.last_enrichment_counts["yahoo_finance_fiis"] = 0
        except Exception as e:
            logger.warning("[Pipeline] Yahoo Finance FII indisponivel: %s", e)
            self.last_enrichment_counts["yahoo_finance_fiis"] = 0

        self.last_enrichment_counts["indicadores_fii"] = len(indicadores)

        if not settings.FII_INDICADORES_PATH:
            enriquecidas = enriquecer_ofertas_fii(ofertas, indicadores)
            self.last_enrichment_counts["ofertas_fii_enriquecidas"] = _contar_fiis_enriquecidos(enriquecidas)
            return enriquecidas

        for ticker, indicador_local in carregar_indicadores_fii(settings.FII_INDICADORES_PATH).items():
            indicadores[ticker] = mesclar_indicadores_fii(indicador_local, indicadores.get(ticker))
        if not indicadores:
            enriquecidas = enriquecer_ofertas_fii(ofertas, indicadores)
            self.last_enrichment_counts["ofertas_fii_enriquecidas"] = _contar_fiis_enriquecidos(enriquecidas)
            return enriquecidas

        logger.info("[Pipeline] Enriquecendo FIIs com %s indicadores", len(indicadores))
        enriquecidas = enriquecer_ofertas_fii(ofertas, indicadores)
        self.last_enrichment_counts["ofertas_fii_enriquecidas"] = _contar_fiis_enriquecidos(enriquecidas)
        return enriquecidas

    async def fetch_curvas(self) -> dict:
        """Busca curvas de referência ANBIMA (DI x PRÉ e NTN-B/ETTJ)."""
        async with self.anbima:
            return await self.anbima.fetch_curvas()


def _normalizar_cnpj(valor) -> str:
    return re.sub(r"\D+", "", str(valor or ""))


def _indicador_emissor_dict(indicador) -> dict:
    dados = asdict(indicador)
    for campo in [
        "divida_total",
        "divida_liquida",
        "roe",
        "roa",
        "margem_liquida",
        "divida_ebitda",
        "cobertura_juros",
        "liquidez_corrente",
    ]:
        try:
            dados[campo] = getattr(indicador, campo)
        except Exception:
            pass
    return dados


def _mesclar_yahoo_em_indicadores(indicadores: dict, yahoo: dict) -> None:
    from .fii_indicadores import IndicadorFII, mesclar_indicadores_fii

    for ticker, quote in yahoo.items():
        fonte = "yahoo_finance"
        campos = {
            "dividend_yield": quote.dividend_yield,
            "p_vp": quote.p_vp,
            "patrimonio_mm": quote.patrimonio_mm,
            "liquidez_diaria_mm": quote.volume_medio,
            "preco_tela": quote.preco,
        }
        indicador = IndicadorFII(
            ticker=ticker,
            dividend_yield=quote.dividend_yield,
            p_vp=quote.p_vp,
            patrimonio_mm=quote.patrimonio_mm,
            liquidez_diaria_mm=quote.volume_medio,
            preco_tela=quote.preco,
            fonte=fonte,
            fontes={campo: fonte for campo, valor in campos.items() if valor is not None},
        )
        indicadores[ticker] = mesclar_indicadores_fii(indicadores.get(ticker), indicador)


def _contar_fiis_enriquecidos(ofertas: List[RawOffer]) -> int:
    return sum(
        1
        for oferta in ofertas
        if isinstance(oferta.metadata, dict) and oferta.metadata.get("fonte_indicadores_fii")
    )
