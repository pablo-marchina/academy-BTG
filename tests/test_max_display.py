from __future__ import annotations

from unittest.mock import patch


API_KEY_HEADER = {"Authorization": "Bearer test-key-123"}


def test_consolidacao_mescla_duplicatas_e_preserva_candidatos():
    from src.collectors.pipeline import CollectionPipeline
    from src.models.raw import RawOffer

    pipeline = CollectionPipeline()
    ofertas = [
        RawOffer(codigo="BRABC1234567", fonte="btg_jina", produto="Debêntures", emissor="Empresa A"),
        RawOffer(
            codigo="BRABC1234567",
            fonte="cvm_sre",
            produto="Debênture",
            emissor="Empresa A S.A.",
            taxa_raw="IPCA + 7,00%",
            metadata={"valor_total": 250_000_000, "rating": "brAA"},
        ),
    ]

    resultado = pipeline._deduplicar(ofertas)

    assert len(resultado) == 1
    oferta = resultado[0]
    assert oferta.fonte == "cvm_sre"
    assert oferta.produto == "debenture"
    assert oferta.taxa_raw == "IPCA + 7,00%"
    assert oferta.metadata["dados_extras"]["volume_mm"] == 250.0
    assert {"Empresa A", "Empresa A S.A."}.issubset(
        {candidato["valor"] for candidato in oferta.metadata["campo_candidatos"]["emissor"]}
    )


def test_api_lista_ofertas_sem_score_e_expõe_metadata_rica():
    from fastapi.testclient import TestClient

    from src.api.app import app
    from src.db.engine import SessionLocal
    from src.db.models import Oferta

    session = SessionLocal()
    codigo = "MAX-DISPLAY-1"
    try:
        session.query(Oferta).filter(Oferta.codigo == codigo).delete()
        session.add(
            Oferta(
                id=codigo,
                codigo=codigo,
                fonte="teste",
                produto="debenture",
                emissor="Oferta Sem Score",
                metadata_json={
                    "dados_extras": {"campo_novo": "valor preservado"},
                    "campo_candidatos": {
                        "taxa_raw": [
                            {"valor": "CDI + 1,10%", "fonte": "pdf", "status": "extraido_pdf", "confianca": 0.41}
                        ]
                    },
                },
            )
        )
        session.commit()

        with patch("src.api.auth.API_KEYS", {"test-key-123"}):
            client = TestClient(app)
            lista = client.get("/ofertas?limite=200", headers=API_KEY_HEADER)
            detalhe = client.get(f"/ofertas/{codigo}/360", headers=API_KEY_HEADER)

        assert lista.status_code == 200
        assert any(item["codigo"] == codigo for item in lista.json())
        assert detalhe.status_code == 200
        body = detalhe.json()
        assert body["dados_extras"]["campo_novo"] == "valor preservado"
        assert body["campo_candidatos"]["taxa_raw"][0]["valor"] == "CDI + 1,10%"
        assert body["campos_preenchidos"]["codigo"] == codigo
    finally:
        session.query(Oferta).filter(Oferta.codigo == codigo).delete()
        session.commit()
        session.close()


def test_normalizar_produto_acentos_maiusculas_e_mojibake():
    from src.analytics.produto_map import normalizar_produto

    assert normalizar_produto("Debêntures") == "debenture"
    assert normalizar_produto("CRA") == "cra"
    assert normalizar_produto("Cotas de Fundo de Investimento Imobiliário") == "fii"
    assert normalizar_produto("debęntures") == "debenture"
