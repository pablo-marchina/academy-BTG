from __future__ import annotations

from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

import pytest

from src.analytics.consolidacao import consolidar_oferta_com_prospecto


def _oferta_mock(**kwargs):
    vals = dict(
        id="ABC123",
        codigo="TEST001",
        fonte="cvm",
        produto="debenture",
        emissor="Emissor Teste",
        indexador="CDI",
        taxa_raw="CDI + 2.5%",
        vencimento="2030-12-31",
        rating="AAA",
        coordenador="BTG Pactual",
        volume_mm=500.0,
        is_taxa_estimada=True,
        is_spread_estimado=False,
        is_rating_estimado=False,
        taxa_cdi=None,
        taxa_ipca=None,
        taxa_pre=None,
        spread_curva_bps=None,
        taxa_liquida=None,
        score_atratividade=None,
        score_confianca=None,
        cluster_peers=None,
        volume_pts=None,
        lastro_pts=None,
        issuer_presenca_pts=None,
        prazo_reserva_pts=None,
        duration_pts=None,
        ticker=None,
        segmento_fii=None,
        gestor=None,
        administrador=None,
        patrimonio_mm=None,
        dividend_yield=None,
        p_vp=None,
        preco_oferta=None,
        preco_tela=None,
        liquidez_diaria_mm=None,
        desconto_premio_tela_pct=None,
        cnpj=None,
        cnpj_emissor=None,
        cnpj_fundo=None,
        razao_social_cnpj=None,
        nome_fantasia=None,
        data_emissao=None,
        data_registro=None,
        tipo_oferta=None,
        garantias=None,
        quantidade_total=None,
        municipio=None,
        uf=None,
        natureza_juridica=None,
        cnae_fiscal_descricao=None,
        situacao_cadastral=None,
        data_inicio_atividade=None,
        endereco=None,
        regime_distribuicao=None,
        mercado_negociacao=None,
        prazo_reserva_dias=None,
        destinacao_recursos=None,
        id_requerimento=None,
        porte=None,
        capital_social=None,
        data_situacao_cadastral=None,
        cep=None,
        especie=None,
        forma=None,
        prazo_dias=None,
        isin=None,
        publico_alvo=None,
        status_ciclo=None,
        url_origem=None,
        qualidade_dados=None,
        staleness_score=None,
        consistency_score=None,
        completeness_score=None,
        metadata_json=None,
        data_coleta=None,
        criado_em=None,
        atualizado_em=None,
    )
    vals.update(kwargs)
    m = MagicMock(spec=[])
    for k, v in vals.items():
        setattr(m, k, v)
    return m


@patch("src.db.engine.SessionLocal")
def test_consolidacao_com_prospecto(mock_sl):
    oferta = _oferta_mock()
    extracao = MagicMock()
    extracao.status = "OK"
    extracao.termos_json = {
        "taxa": 15.2,
        "indexador": "CDI",
        "prazo_meses": 60,
        "pagina_dos_termos": 42,
        "trecho_dos_termos": "Remuneração de CDI + 15,2% a.a.",
    }
    extracao.criado_em = datetime.now(timezone.utc)

    q1 = MagicMock()
    q1.filter.return_value.first.return_value = oferta
    q2 = MagicMock()
    q2.join.return_value.filter.return_value.first.return_value = extracao

    session = MagicMock()
    session.query.side_effect = [q1, q2]
    mock_sl.return_value = session

    result = consolidar_oferta_com_prospecto("TEST001")

    assert result["taxa_estimada"] is False
    assert result["taxa_raw"] == "15.2"
    assert result["indexador"] == "CDI"
    assert result["metadados_fonte"]["fonte"] == "prospecto"
    assert result["metadados_fonte"]["pagina"] == 42
    assert result["metadados_fonte"]["trecho"] == "Remuneração de CDI + 15,2% a.a."


@patch("src.db.engine.SessionLocal")
def test_consolidacao_sem_prospecto(mock_sl):
    oferta = _oferta_mock()

    q1 = MagicMock()
    q1.filter.return_value.first.return_value = oferta
    q2 = MagicMock()
    q2.join.return_value.filter.return_value.first.return_value = None

    session = MagicMock()
    session.query.side_effect = [q1, q2]
    mock_sl.return_value = session

    result = consolidar_oferta_com_prospecto("TEST001")

    assert result["taxa_estimada"] is True
    assert result["metadados_fonte"]["fonte"] == "estimado"
    assert result["codigo"] == "TEST001"


@patch("src.db.engine.SessionLocal")
def test_consolidacao_quarentena(mock_sl):
    oferta = _oferta_mock()

    q1 = MagicMock()
    q1.filter.return_value.first.return_value = oferta
    q2 = MagicMock()
    q2.join.return_value.filter.return_value.first.return_value = None

    session = MagicMock()
    session.query.side_effect = [q1, q2]
    mock_sl.return_value = session

    result = consolidar_oferta_com_prospecto("TEST001")

    assert result["taxa_estimada"] is True
