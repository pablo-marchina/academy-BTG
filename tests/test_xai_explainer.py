from __future__ import annotations

import pytest

from src.analytics.xai_explainer import (
    decompor_atratividade_rv,
    decompor_emissao_fii,
    decompor_taxa_rf,
    obter_xai_para_oferta,
)


def test_decompor_taxa_rf_com_dados_minimos():
    oferta = {
        "taxa_raw": "12.5",
        "indexador": "CDI",
        "rating": "AAA",
        "emissor": "Teste Emissor",
        "prazo_meses": 60,
    }
    result = decompor_taxa_rf(oferta, cdi_anual=14.25, ipca_anual=4.5)
    assert result.taxa_observada > 0
    assert len(result.drivers) >= 3
    assert result.confianca_agregada in ("alta", "media", "baixa")


def test_decompor_taxa_rf_sem_taxa():
    oferta = {"indexador": "CDI", "emissor": "Teste"}
    result = decompor_taxa_rf(oferta)
    assert result.taxa_estimada is True


def test_decompor_atratividade_rv():
    oferta = {
        "preco_min": 10.0,
        "preco_max": 12.0,
        "volume_mm": 500,
        "coordenador": "BTG Pactual",
        "emissor": "Teste RV",
    }
    result = decompor_atratividade_rv(oferta)
    assert len(result.drivers) >= 3


def test_decompor_emissao_fii():
    oferta = {
        "patrimonio_mm": 2000,
        "dividend_yield": 12.5,
        "p_vp": 0.95,
        "liquidez_diaria_mm": 5.0,
        "gestor": "BTG Pactual",
        "segmento_fii": "logistica",
    }
    result = decompor_emissao_fii(oferta)
    assert len(result.drivers) >= 4


def test_obter_xai_para_oferta_fii():
    oferta = {"produto": "fii", "segmento_fii": "logistica", "gestor": "XP"}
    result = obter_xai_para_oferta(oferta)
    assert "drivers" in result
    assert "taxa_observada" in result


def test_obter_xai_para_oferta_rf():
    oferta = {
        "produto": "debenture",
        "taxa_raw": "CDI + 2.5%",
        "indexador": "CDI",
        "emissor": "Teste",
    }
    result = obter_xai_para_oferta(oferta)
    assert "drivers" in result
