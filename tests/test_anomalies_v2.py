from __future__ import annotations

import pytest

from src.analytics.anomalies_v2 import detectar_anomalias_v2


def test_detectar_anomalias_v2_sem_dados():
    oferta = {"produto": "debenture"}
    anomalias = detectar_anomalias_v2(oferta)
    assert isinstance(anomalias, list)


def test_detectar_anomalias_v2_com_spread():
    oferta = {
        "produto": "debenture",
        "spread_bps": 500,
        "indexador": "CDI",
        "rating": "AAA",
    }
    anomalias = detectar_anomalias_v2(oferta)
    assert isinstance(anomalias, list)


def test_detectar_anomalias_prazo_atipico():
    oferta = {
        "produto": "debenture",
        "prazo_meses": 360,
        "spread_bps": 100,
    }
    anomalias = detectar_anomalias_v2(oferta)
    assert isinstance(anomalias, list)
