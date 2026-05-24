from datetime import date

from src.analytics.ciclo import inferir_status_ciclo


def test_inferir_status_em_reserva_por_prazo_demo():
    oferta = {"metadata": {"prazo_reserva_dias": 10}}

    assert inferir_status_ciclo(oferta, hoje=date(2026, 5, 24)) == "em_reserva"


def test_inferir_status_encerrada_por_data_fim():
    oferta = {"metadata": {"data_fim_reserva": "2026-05-20"}}

    assert inferir_status_ciclo(oferta, hoje=date(2026, 5, 24)) == "encerrada"


def test_inferir_status_liquidada_por_data_liquidacao():
    oferta = {"metadata": {"data_liquidacao": "2026-05-23"}}

    assert inferir_status_ciclo(oferta, hoje=date(2026, 5, 24)) == "liquidada"
