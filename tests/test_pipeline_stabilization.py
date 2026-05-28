from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace

import pytest


@pytest.mark.asyncio
async def test_pipeline_enriquece_dfp_por_cnpj(monkeypatch):
    from src.collectors.cvm_dfp import IndicadorEmissor
    from src.collectors.pipeline import CollectionPipeline
    from src.models.raw import RawOffer

    async def fake_dfp(cnpjs=None, anos=None):
        assert cnpjs == ["12345678000199"]
        return {
            "12345678000199": IndicadorEmissor(
                cnpj="12345678000199",
                razao_social="Emissor Teste",
                ano=2025,
                ativo_total=1000.0,
                patrimonio_liquido=400.0,
            )
        }

    monkeypatch.setattr("src.collectors.pipeline.coletar_dfp_emissores", fake_dfp)
    pipeline = CollectionPipeline()
    ofertas = [
        RawOffer(
            codigo="TESTE1",
            produto="debenture",
            emissor="Emissor Teste",
            metadata={"cnpj_emissor": "12.345.678/0001-99"},
        )
    ]

    enriquecidas = await pipeline._enriquecer_dfp_emissores(ofertas)

    meta = enriquecidas[0].metadata
    assert meta["dados_extras"]["cvm_dfp"]["ativo_total"] == 1000.0
    assert meta["campo_fontes"]["ativo_total"]["fonte"] == "cvm_dfp"
    assert pipeline.last_enrichment_counts["cvm_dfp_emissores"] == 1


@pytest.mark.asyncio
async def test_pipeline_fii_usa_tickers_das_ofertas(monkeypatch):
    from src.collectors.fii_indicadores import IndicadorFII
    from src.collectors.pipeline import CollectionPipeline
    from src.collectors.yahoo_finance import YahooFIIQuote
    from src.models.raw import RawOffer

    chamadas = {"oficiais": None, "yahoo": None}

    async def fake_oficiais(tickers):
        chamadas["oficiais"] = list(tickers)
        return {
            "BTLG11": IndicadorFII(
                ticker="BTLG11",
                dividend_yield=0.09,
                fonte="fundamentus:fii",
                fontes={"dividend_yield": "fundamentus:fii"},
            )
        }

    async def fake_yahoo(tickers):
        chamadas["yahoo"] = list(tickers)
        return {"BTLG11": YahooFIIQuote("BTLG11", preco=101.5, p_vp=0.97)}

    monkeypatch.setattr("src.collectors.pipeline.coletar_indicadores_fii_fontes_oficiais", fake_oficiais)
    monkeypatch.setattr("src.collectors.pipeline.coletar_yahoo_fii", fake_yahoo)
    pipeline = CollectionPipeline()
    ofertas = [RawOffer(codigo="FII1", produto="fii", metadata={"ticker": "BTLG11"})]

    enriquecidas = await pipeline._enriquecer_fiis(ofertas)

    assert chamadas["oficiais"] == ["BTLG11"]
    assert chamadas["yahoo"] == ["BTLG11"]
    assert "KNRI11" not in chamadas["yahoo"]
    assert enriquecidas[0].metadata["dividend_yield"] == 0.09
    assert enriquecidas[0].metadata["preco_tela"] == 101.5
    assert pipeline.last_enrichment_counts["yahoo_finance_fiis"] == 1


def test_relatorio_expansao_inclui_documentos_cvm_ipe():
    from src.collectors.pipeline import CollectionPipeline
    from src.models.raw import RawDocument, RawOffer

    relatorio = CollectionPipeline._relatorio_expansao(
        [RawOffer(codigo="1", fonte="cvm_sre", produto="debenture")],
        [RawDocument(fonte="cvm")],
        [],
        {"cvm_dfp_emissores": 0},
    )

    assert relatorio["documentos_por_fonte"] == {"cvm_ipe": 1}
    assert relatorio["enriquecimentos"]["cvm_dfp_emissores"] == 0


def test_anbima_secundario_404_retorna_lista_vazia(monkeypatch):
    from src.collectors import anbima_secundario

    class Resp:
        status_code = 404

        def raise_for_status(self):
            raise AssertionError("nao deveria chamar raise_for_status em 404")

    monkeypatch.setattr(anbima_secundario.requests, "get", lambda *args, **kwargs: Resp())

    assert anbima_secundario.obter_taxas_secundario("cri") == []


@pytest.mark.asyncio
async def test_anbima_sem_permissao_nao_quebra_pipeline(monkeypatch):
    from datetime import date

    from src.collectors.anbima import ANBIMACollector

    async def fake_get_auth(url, params=None):
        return {}

    coletor = ANBIMACollector()
    coletor._ativa = True
    monkeypatch.setattr(coletor, "_get_auth", fake_get_auth)

    assert await coletor._fetch_titulos("CRI", date.today()) == []


def test_tesouro_404_retorna_lista_vazia(monkeypatch):
    from src.collectors import tesouro

    class Resp:
        status_code = 404
        text = ""

        def json(self):
            return {}

        def raise_for_status(self):
            raise AssertionError("nao deveria chamar raise_for_status em 404")

    monkeypatch.setattr(tesouro.requests, "get", lambda *args, **kwargs: Resp())

    assert tesouro.coletar_curva_tesouro() == []


def test_stats_e_historico_suportam_banco_vazio(monkeypatch):
    from src.api import app as api_app

    class EmptyQuery:
        def count(self):
            return 0

        def filter(self, *args, **kwargs):
            return self

        def with_entities(self, *args, **kwargs):
            return self

        def order_by(self, *args, **kwargs):
            return self

        def limit(self, *args, **kwargs):
            return self

        def all(self):
            return []

        def first(self):
            return None

    class EmptyDb:
        def query(self, *args, **kwargs):
            return EmptyQuery()

    monkeypatch.setattr(api_app, "init_db", lambda: None)
    db = EmptyDb()

    stats = api_app.stats(db=db, _=None)
    historico = api_app.pipeline_historico(db=db, _=None)

    assert stats.total_ofertas == 0
    assert stats.com_score == 0
    assert historico == []
