"""Testes de integracao - validam que componentes principais carregam."""

from unittest.mock import patch

import pytest

pytestmark = pytest.mark.slow


class TestPipelineIntegration:
    def test_state_graph_compila(self):
        from src.agents.gestor import build_gestor

        g = build_gestor()
        nodes = list(g.get_graph().nodes)
        assert "__start__" in nodes
        assert "coletar" in nodes
        assert "analisar" in nodes
        assert "sintetizar" in nodes
        assert "__end__" in nodes

    def test_todos_coletores_importam(self):
        from src.collectors import (
            ANBIMACollector,
            BCBCollector,
            CollectionPipeline,
            CVMCollector,
            PlatformCollector,
            RICollector,
            SecuritizadoraCollector,
        )

        assert ANBIMACollector.name == "anbima"
        assert BCBCollector.name == "bcb"
        assert CVMCollector.name == "cvm"
        assert CollectionPipeline
        assert PlatformCollector
        assert SecuritizadoraCollector
        assert RICollector

    def test_fastapi_app_cria(self):
        pytest.importorskip("fastapi")
        from src.api.app import app

        routes = [r.path for r in app.routes]
        assert "/" in routes
        assert "/health" in routes
        assert "/metrics" in routes
        assert "/ofertas" in routes
        assert "/match" in routes
        assert "/stats" in routes
        assert "/ml/treinar" in routes
        assert "/ml/anomalias" in routes

    def test_ml_modelos_carregam(self):
        from src.analytics.anomalies import detectar_anomalia
        from src.analytics.score_ml import prever_score
        from src.analytics.score_xgb import prever_xgboost

        assert callable(prever_xgboost)
        assert callable(prever_score)
        assert callable(detectar_anomalia)

    def test_notifiers_carregam(self):
        pytest.importorskip("slack_sdk")
        from src.notifiers.multi_channel import alertar_todos_canais
        from src.notifiers.slack import enviar_slack
        from src.notifiers.telegram import enviar_mensagem, formatar_alerta_oferta
        from src.notifiers.webhook import enviar_webhook

        assert callable(formatar_alerta_oferta)
        assert callable(enviar_mensagem)
        assert callable(enviar_slack)
        assert callable(alertar_todos_canais)
        assert callable(enviar_webhook)

    def test_exporters_carregam(self):
        from src.analytics.relatorio import gerar_relatorio_carteira, gerar_relatorio_research

        assert callable(gerar_relatorio_research)
        assert callable(gerar_relatorio_carteira)

    def test_cache_carregam(self):
        from src.db.cache import cache_delete, cache_get, cache_set

        assert callable(cache_get)
        assert callable(cache_set)
        assert callable(cache_delete)

    def test_retention_carregam(self):
        from src.db.retention import limpar_dados_antigos

        assert callable(limpar_dados_antigos)

    def test_anomalia_sem_dados(self):
        import numpy as np

        from src.analytics.anomalies import detectar_anomalia

        with patch("src.analytics.anomalies._carregar_features") as mock_features:
            mock_features.return_value = np.array([])
            r = detectar_anomalia({"spread_bps": 50, "score_total": 70, "volume_mm": 100})
            assert "erro" in r
