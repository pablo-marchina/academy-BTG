"""Testes para a API FastAPI."""
from unittest.mock import patch

import pytest
from sqlalchemy import text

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
        assert "/complementos/gerar" in routes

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

    def test_sem_api_key_rejeitado(self, monkeypatch):
        from fastapi.testclient import TestClient

        from src.api.app import app
        monkeypatch.setenv("ENV", "production")
        monkeypatch.setenv("API_AUTH_DISABLED", "false")
        client = TestClient(app)
        r = client.get("/stats")
        assert r.status_code == 401

    def test_auth_desabilitada_em_desenvolvimento(self, monkeypatch):
        from fastapi.testclient import TestClient

        from src.api.app import app
        monkeypatch.setenv("ENV", "development")
        monkeypatch.setenv("API_AUTH_DISABLED", "true")
        client = TestClient(app)
        r = client.get("/stats")
        assert r.status_code == 200

    def test_cors_localhost_vite(self):
        from fastapi.testclient import TestClient

        from src.api.app import app
        client = TestClient(app)
        r = client.options(
            "/stats",
            headers={
                "Origin": "http://localhost:5173",
                "Access-Control-Request-Method": "GET",
            },
        )
        assert r.status_code == 200
        assert r.headers["access-control-allow-origin"] == "http://localhost:5173"

    def test_complementos_gerar_endpoint(self):
        from fastapi.testclient import TestClient

        from src.api.app import app
        client = TestClient(app)
        with patch("src.analytics.complementos.gerar_complementos_universais") as gerar:
            r = client.post("/complementos/gerar", headers=API_KEY_HEADER)
        assert r.status_code == 200
        assert r.json()["status"] == "ok"
        gerar.assert_called_once()

    def test_complementos_gerar_endpoint_filtra_codigo(self):
        from fastapi.testclient import TestClient

        from src.api.app import app
        from src.db.engine import SessionLocal
        from src.db.models import Oferta

        codigo_alvo = "API-COMP-FILTRO-1"
        codigo_outro = "API-COMP-FILTRO-2"
        session = SessionLocal()
        try:
            session.execute(text("PRAGMA foreign_keys=OFF"))
            session.query(Oferta).filter(Oferta.codigo.in_([codigo_alvo, codigo_outro])).delete(synchronize_session=False)
            session.add_all(
                [
                    Oferta(id=codigo_alvo, codigo=codigo_alvo, fonte="cvm_sre", produto="debenture", emissor="Empresa A"),
                    Oferta(id=codigo_outro, codigo=codigo_outro, fonte="cvm_sre", produto="cri", emissor="Empresa B"),
                ]
            )
            session.commit()
        finally:
            session.close()

        client = TestClient(app)
        codigos_processados = []

        def capturar(ofertas, _macro):
            codigos_processados.extend(oferta.codigo for oferta in ofertas)
            return len(ofertas)

        with patch("src.analytics.complementos.gerar_complementos_universais", side_effect=capturar) as gerar:
            r = client.post(f"/complementos/gerar?codigo={codigo_alvo}", headers=API_KEY_HEADER)

        assert r.status_code == 200
        assert r.json()["ofertas_processadas"] == 1
        gerar.assert_called_once()
        assert codigos_processados == [codigo_alvo]

    def test_graphrag_query_aceita_json_documentado(self):
        from fastapi.testclient import TestClient

        from src.api.app import app
        client = TestClient(app)
        r = client.post("/graphrag/query", json={"query": "resumo do mercado"}, headers=API_KEY_HEADER)
        assert r.status_code == 200
        assert "resposta" in r.json()

    def test_score_historico_endpoint(self):
        from fastapi.testclient import TestClient

        from src.api.app import app
        from src.db.engine import SessionLocal
        from src.db.models import ScoreLog

        codigo = "API-SCORE-HIST-1"
        session = SessionLocal()
        try:
            session.query(ScoreLog).filter(ScoreLog.oferta_id == codigo).delete()
            session.add(ScoreLog(oferta_id=codigo, score_total=78.5, score_confianca=0.83, decomposicao={"rating": 12}))
            session.commit()

            client = TestClient(app)
            r = client.get(f"/analytics/score/{codigo}/historico", headers=API_KEY_HEADER)

            assert r.status_code == 200
            data = r.json()
            assert data["codigo"] == codigo
            assert data["total"] == 1
            assert data["historico"][0]["score_total"] == 78.5
            assert data["historico"][0]["decomposicao"] == {"rating": 12}
        finally:
            session.query(ScoreLog).filter(ScoreLog.oferta_id == codigo).delete()
            session.commit()
            session.close()

    def test_market_fii_endpoint(self):
        from fastapi.testclient import TestClient

        from src.api.app import app
        from src.collectors.yahoo_finance import YahooFIIQuote

        async def fake_coletar(tickers):
            return {
                "KNRI11": YahooFIIQuote(
                    ticker=tickers[0].upper(),
                    preco=142.5,
                    dividend_yield=0.091,
                    p_vp=0.98,
                )
            }

        client = TestClient(app)
        with patch("src.collectors.yahoo_finance.coletar_yahoo_fii", side_effect=fake_coletar):
            r = client.get("/market/fii/KNRI11", headers=API_KEY_HEADER)

        assert r.status_code == 200
        data = r.json()
        assert data["ticker"] == "KNRI11"
        assert data["fonte"] == "yahoo_finance"
        assert data["dados"]["preco"] == 142.5
