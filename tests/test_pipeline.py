"""Testes para o pipeline de coleta."""
import asyncio
import os

import pytest


class TestDeduplicacao:
    def test_dedup_mantem_melhor_fonte(self):
        from src.collectors.pipeline import PRIORIDADE_FONTE, CollectionPipeline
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

    def test_resumo_fontes_contabiliza_origem_dos_campos(self):
        from src.agents.gestor import _resumo_fontes

        resumo = _resumo_fontes([
            {
                "fonte": "cvm_sre",
                "metadata": {
                    "fontes_indicadores_fii": {
                        "dividend_yield": "fundamentus:fii",
                        "p_vp": "fundamentus:fii",
                    }
                },
            },
            {"fonte": "anbima", "metadata": {}},
        ])

        assert resumo["ofertas_por_fonte"] == {"anbima": 1, "cvm_sre": 1}
        assert resumo["campos_por_fonte"] == {"fundamentus:fii": 2}
        assert resumo["ofertas_com_fontes_campo"] == 1

    def test_analisar_nao_cria_curva_ntnb_sintetica(self, monkeypatch):
        from src.agents.nodes import analisar

        curvas_recebidas = {}

        def fake_normalizar_oferta(_oferta, curvas):
            curvas_recebidas.update(curvas)
            return {"spread_bps": None, "taxa_observada": False}

        monkeypatch.setattr(analisar.normalizacao, "normalizar_oferta", fake_normalizar_oferta)
        monkeypatch.setattr(analisar, "derivar_oferta_dict", lambda oferta, _macro: oferta)
        monkeypatch.setattr(analisar, "calcular_score", lambda *_args, **_kwargs: {"score_total": 0})
        monkeypatch.setattr(analisar, "clusterizar_ofertas", lambda ofertas, **_kwargs: ofertas)

        state = {
            "ofertas": [{"produto": "debenture", "indexador": "IPCA", "taxa_raw": "IPCA+6%"}],
            "macro": {"curva_di": {12: 14.0}},
            "curvas": {},
            "analise": {},
        }

        analisar.node_analisar(state)

        assert curvas_recebidas == {"di_pre": {12: 14.0}}
        assert "ntnb" not in curvas_recebidas


class TestPipelineRun:
    @pytest.mark.asyncio
    @pytest.mark.slow
    @pytest.mark.live
    @pytest.mark.skipif(os.getenv("RUN_LIVE_TESTS") != "1", reason="Defina RUN_LIVE_TESTS=1 para validar fontes externas")
    async def test_run_real_coleta_recente(self):
        from datetime import date, timedelta

        from src.collectors.pipeline import CollectionPipeline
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
