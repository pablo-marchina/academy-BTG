"""Testes para a API FastAPI."""
from unittest.mock import patch

import pytest

pytest.importorskip("fastapi")

API_KEY_HEADER = {"Authorization": "Bearer test-key-123"}


@pytest.fixture(autouse=True)
def mock_api_keys():
    with patch("src.api.auth.API_KEYS", {"test-key-123"}):
        yield


class TestAPI:
    def test_app_cria(self):
        from src.api.app import app
        assert app.title == "BTG Intelligence API"
        routes = {r.path for r in app.routes}
        assert "/" in routes
        assert "/health" in routes
        assert "/metrics" in routes
        assert "/ofertas" in routes
        assert "/match" in routes
        assert "/stats" in routes
        assert "/ofertas/{codigo}/evidencias" in routes
        assert "/ofertas/{codigo}/briefing" in routes
        assert "/qualidade/ofertas" in routes

    def test_root_endpoint(self):
        from fastapi.testclient import TestClient

        from src.api.app import app
        client = TestClient(app)
        r = client.get("/")
        assert r.status_code == 200
        data = r.json()
        assert data["api"] == "BTG Intelligence"
        assert "docs" in data
        assert "endpoints" in data

    def test_health_endpoint(self):
        from fastapi.testclient import TestClient

        from src.api.app import app
        client = TestClient(app)
        r = client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"

    def test_stats_endpoint(self):
        from fastapi.testclient import TestClient

        from src.api.app import app
        client = TestClient(app)
        r = client.get("/stats", headers=API_KEY_HEADER)
        assert r.status_code == 200
        data = r.json()
        assert "total_ofertas" in data

    def test_match_endpoint_perfil_invalido(self):
        from fastapi.testclient import TestClient

        from src.api.app import app
        client = TestClient(app)
        r = client.post("/match?perfil=invalido", headers=API_KEY_HEADER)
        assert r.status_code == 400

    def test_metrics_endpoint(self):
        from fastapi.testclient import TestClient

        from src.api.app import app
        client = TestClient(app)
        r = client.get("/metrics")
        assert r.status_code == 200
        assert b"btg_" in r.content

    def test_ofertas_endpoint(self):
        from fastapi.testclient import TestClient

        from src.api.app import app
        client = TestClient(app)
        r = client.get("/ofertas?limite=5", headers=API_KEY_HEADER)
        assert r.status_code == 200
        assert isinstance(r.json(), list)

    def test_qualidade_ofertas_endpoint(self):
        from fastapi.testclient import TestClient

        from src.api.app import app
        client = TestClient(app)
        r = client.get("/qualidade/ofertas?limite=5", headers=API_KEY_HEADER)
        assert r.status_code == 200
        data = r.json()
        assert "completude_media" in data
        assert "percentual_com_complemento" in data
        assert "percentual_areas_completas" in data
        assert "areas_vazias" in data
        assert "ofertas" in data

    def test_sem_api_key_rejeitado(self):
        from fastapi.testclient import TestClient

        from src.api.app import app
        client = TestClient(app)
        r = client.get("/stats")
        assert r.status_code == 401

    def test_graphrag_query_aceita_json_documentado(self):
        from fastapi.testclient import TestClient

        from src.api.app import app
        client = TestClient(app)
        r = client.post("/graphrag/query", json={"query": "resumo do mercado"}, headers=API_KEY_HEADER)
        assert r.status_code == 200
        assert "resposta" in r.json()
