from __future__ import annotations

import pytest

from src.analytics.lastro_decoder import decodificar_lastro


def test_decodificar_lastro_cri():
    oferta = {"produto": "CRI", "garantias": "real"}
    result = decodificar_lastro(oferta)
    assert result["tipo_lastro"] == "recebiveis_imobiliarios"
    assert result["score_qualidade"] >= 90


def test_decodificar_lastro_cra():
    oferta = {"produto": "CRA", "garantias": "fidejussoria"}
    result = decodificar_lastro(oferta)
    assert result["tipo_lastro"] == "recebiveis_do_agronegocio"
    assert result["score_qualidade"] >= 70


def test_decodificar_lastro_debenture():
    oferta = {"produto": "debenture", "garantias": "quirografaria"}
    result = decodificar_lastro(oferta)
    assert result["tipo_lastro"] == "debentures"


def test_decodificar_lastro_fii():
    oferta = {"produto": "fii", "segmento_fii": "logistica"}
    result = decodificar_lastro(oferta)
    assert result["tipo_lastro"] == "cotas_de_fii"


def test_decodificar_lastro_desconhecido():
    oferta = {"produto": "outro"}
    result = decodificar_lastro(oferta)
    assert result["tipo_lastro"] == "nao_especificado"
