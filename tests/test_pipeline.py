"""Testes para o pipeline de coleta."""
import asyncio
import os
import pytest


class TestDeduplicacao:
    def test_dedup_mantem_melhor_fonte(self):
        from src.collectors.pipeline import CollectionPipeline, PRIORIDADE_FONTE
        from src.models.raw import RawOffer
        p = CollectionPipeline()
        ofertas = [
            RawOffer(codigo="ABC123", fonte="btg_html", emissor="Empresa A", produto="debenture"),
            RawOffer(codigo="ABC123", fonte="anbima", emissor="Empresa A", produto="debenture"),
        ]
        resultado = p._deduplicar(ofertas)
        assert len(resultado) == 1
        assert resultado[0]["fonte"] == "anbima"

    def test_dedup_sem_codigo_mantem_todos(self):
        from src.collectors.pipeline import CollectionPipeline
        from src.models.raw import RawOffer
        p = CollectionPipeline()
        ofertas = [
            RawOffer(codigo="", fonte="btg_html", emissor="A"),
            RawOffer(codigo="", fonte="xp_html", emissor="B"),
        ]
        resultado = p._deduplicar(ofertas)
        assert len(resultado) == 2

    def test_dedup_oferta_unica(self):
        from src.collectors.pipeline import CollectionPipeline
        from src.models.raw import RawOffer
        p = CollectionPipeline()
        ofertas = [RawOffer(codigo="UNICO", fonte="anbima")]
        resultado = p._deduplicar(ofertas)
        assert len(resultado) == 1

    def test_dedup_vazio(self):
        from src.collectors.pipeline import CollectionPipeline
        p = CollectionPipeline()
        assert p._deduplicar([]) == []

    def test_prioridade_fonte_anbima_mais_confiavel(self):
        from src.collectors.pipeline import PRIORIDADE_FONTE
        assert PRIORIDADE_FONTE["anbima"] < PRIORIDADE_FONTE["cvm"]
        assert PRIORIDADE_FONTE["cvm"] < PRIORIDADE_FONTE["btg_api"]


class TestPipelineRun:
    @pytest.mark.asyncio
    async def test_run_demo_fii_sem_rede(self):
        from src.collectors.pipeline import CollectionPipeline
        from datetime import date

        p = CollectionPipeline()
        ofertas, docs, macro = await p.run(
            data_inicio=date.today(),
            data_fim=date.today(),
            baixar_pdfs=False,
            demo=True,
        )

        assert len(ofertas) >= 5
        assert docs == []
        assert macro["regime_mercado"] == "demo_fechamento_spreads"
        assert all(o.get("fonte") == "demo_fii" for o in ofertas)
        assert all(o.get("produto") == "fii" for o in ofertas)

    @pytest.mark.asyncio
    @pytest.mark.slow
    @pytest.mark.live
    @pytest.mark.skipif(os.getenv("RUN_LIVE_TESTS") != "1", reason="Defina RUN_LIVE_TESTS=1 para validar fontes externas")
    async def test_run_real_coleta_recente(self):
        from src.collectors.pipeline import CollectionPipeline
        from datetime import date, timedelta
        from src.config import settings

        p = CollectionPipeline()
        data_inicio = date.today() - timedelta(days=settings.DATE_LOOKBACK_DAYS)

        ofertas, docs, macro = await asyncio.wait_for(
            p.run(data_inicio=data_inicio, data_fim=date.today(), baixar_pdfs=False),
            timeout=240,
        )

        assert macro
        assert len(ofertas) > 0 or len(docs) > 0
        assert any(o.get("fonte") in {"cvm_resolucao160", "cvm_sre", "btg_jina", "xp_jina", "genial_jina"} for o in ofertas)
