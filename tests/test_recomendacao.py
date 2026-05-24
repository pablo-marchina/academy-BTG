from src.analytics.recomendacao import gerar_briefing_oferta


def test_gerar_briefing_fii_prioriza_com_evidencia():
    briefing = gerar_briefing_oferta(
        {
            "codigo": "DEMO-BTLG11-13",
            "produto": "fii",
            "emissor": "BTLG11",
            "score_atratividade": 82,
            "score_confianca": 0.9,
            "dividend_yield": 0.098,
            "p_vp": 0.94,
            "liquidez_diaria_mm": 8.5,
            "desconto_premio_tela_pct": -2.0,
            "gestor": "BTG Pactual",
            "coordenador": "BTG Pactual",
        },
        evidencias_count=4,
    )

    assert briefing["recomendacao"] == "priorizar"
    assert briefing["qualidade"] == "alta"
    assert "dividend yield competitivo" in " ".join(briefing["argumentos"])
    assert "# Briefing" in briefing["markdown"]


def test_gerar_briefing_exige_validacao_sem_evidencia():
    briefing = gerar_briefing_oferta(
        {
            "codigo": "OFERTA-1",
            "produto": "debenture",
            "emissor": "Emissor Teste",
            "score_atratividade": 70,
            "score_confianca": 0.8,
            "spread_curva_bps": 120,
            "rating": "AA",
        },
        evidencias_count=0,
    )

    assert briefing["recomendacao"] == "validar antes de distribuir"
    assert "taxa/preco ainda sem evidencia documental" in briefing["riscos"]
