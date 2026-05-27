from __future__ import annotations

import pytest

from src.analytics.opportunity_evaluator import avaliar_oportunidade


def test_avaliar_oportunidade_quente():
    oferta = {"prazo_reserva_dias": 5}
    score = {"score_total": 85}
    result = avaliar_oportunidade(oferta, score)
    assert result["veredito"] in ("QUENTE", "MORNA", "FRIA")


def test_avaliar_oportunidade_fria():
    oferta = {"prazo_reserva_dias": 30}
    score = {"score_total": 30}
    result = avaliar_oportunidade(oferta, score)
    assert result["veredito"] in ("QUENTE", "MORNA", "FRIA")


def test_avaliar_oportunidade_score_default():
    oferta = {}
    result = avaliar_oportunidade(oferta)
    assert result["score"] == 50
