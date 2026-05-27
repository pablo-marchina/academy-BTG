"""Testes do score de atratividade."""
import pytest

from src.analytics.score import (
    GARANTIA_PONTOS,
    RATING_PONTOS,
    calcular_garantia_pontos,
    calcular_rating_pontos,
    calcular_score,
    calcular_score_fii,
)


class TestCalcularRatingPontos:
    def test_aaa(self):
        assert calcular_rating_pontos("AAA") == RATING_PONTOS["AAA"]

    def test_aa_mais(self):
        assert calcular_rating_pontos("AA+") == RATING_PONTOS["AA+"]

    def test_none(self):
        assert calcular_rating_pontos(None) == 0

    def test_vazio(self):
        assert calcular_rating_pontos("") == 0


class TestCalcularGarantiaPontos:
    def test_real(self):
        assert calcular_garantia_pontos("real") == GARANTIA_PONTOS["real"]

    def test_fidejussoria(self):
        assert calcular_garantia_pontos("fidejussoria") == GARANTIA_PONTOS["fidejussoria"]

    def test_vazio(self):
        assert calcular_garantia_pontos("") == GARANTIA_PONTOS[""]


class TestCalcularScore:
    def test_score_basico(self):
        oferta = {
            "produto": "debenture",
            "indexador": "CDI",
            "taxa_raw": "1.35",
            "rating": "AA+",
            "coordenador": "BTG",
            "codigo": "ABC123",
            "vencimento": "2030-01-01",
        }
        normalizado = {"spread_bps": 80}
        r = calcular_score(oferta, normalizado)
        assert 0 <= r["score_total"] <= 100
        assert 0 <= r["score_confianca"] <= 1
        assert "decomposicao" in r
        assert "componentes" in r

    def test_sem_rating_diminui_score(self):
        oferta_com = {"rating": "AAA", "codigo": "X", "vencimento": "2030-01-01", "taxa_raw": "1.35"}
        oferta_sem = {"rating": None, "codigo": "Y", "vencimento": "2030-01-01", "taxa_raw": "1.35"}
        r_com = calcular_score(oferta_com, {"spread_bps": 50})
        r_sem = calcular_score(oferta_sem, {"spread_bps": 50})
        assert r_com["score_total"] > r_sem["score_total"]

    def test_confidence_cai_sem_codigo(self):
        oferta = {"codigo": "", "vencimento": "2030-01-01"}
        r = calcular_score(oferta, normalizado={"spread_bps": 50})
        assert r["score_confianca"] < 1.0

    def test_score_fii_usa_indicadores_imobiliarios(self):
        oferta = {
            "produto": "fii",
            "codigo": "BTLG11-OFERTA",
            "coordenador": "BTG",
            "dividend_yield": 12.5,
            "p_vp": 0.96,
            "patrimonio_mm": 3200,
            "liquidez_diaria_mm": 11,
            "preco_oferta": 100,
            "preco_tela": 103,
            "gestor": "BTG Asset",
        }
        r = calcular_score_fii(oferta)
        assert r["score_total"] > 70
        assert r["taxa_observada"] is True
        assert r["fii_metricas"]["desconto_premio_tela_pct"] == 2.91
        assert "p_v_p" not in r["decomposicao"]
        assert "p_vp" in r["decomposicao"]

    def test_score_fii_normaliza_dividend_yield_fracionario(self):
        percentual = calcular_score_fii({
            "produto": "fii",
            "codigo": "FII-PCT",
            "dividend_yield": 9.84,
            "p_vp": 0.96,
        })
        fracionario = calcular_score_fii({
            "produto": "fii",
            "codigo": "FII-FRAC",
            "dividend_yield": 0.0984,
            "p_vp": 0.96,
        })

        assert fracionario["fii_metricas"]["dividend_yield"] == pytest.approx(9.84)
        assert fracionario["decomposicao"]["yield"] == percentual["decomposicao"]["yield"]

    def test_calcular_score_encaminha_fii(self):
        r = calcular_score({"produto": "fii", "dividend_yield": 10, "codigo": "X"})
        assert "fii_metricas" in r

    def test_score_considera_dados_operacionais_no_decomposicao(self):
        oferta = {
            "produto": "debenture",
            "codigo": "ABC123",
            "taxa_raw": "1.35",
            "vencimento": "2030-01-01",
            "coordenador": "BTG",
            "metadata": {
                "cnpj": "12.345.678/0001-90",
                "administrador": "Admin",
                "gestor": "Gestor",
                "custodiante": "Custodiante",
                "escriturador": "Escriturador",
                "documentos_vinculados": 2,
                "regime_distribuicao": "Melhores Esforcos",
                "mercado_negociacao": "B3",
            },
        }

        r = calcular_score(oferta, {"spread_bps": 80})

        assert r["decomposicao"]["dados_operacionais"] > 70
        assert r["componentes"]["complexidade_pts"] >= 70

    def test_score_fii_considera_qualidade_operacional(self):
        oferta = {
            "produto": "fii",
            "codigo": "FII-OFERTA",
            "metadata": {
                "cnpj": "66.629.246/0001-35",
                "gestor": "Gestor",
                "administrador": "Administrador",
                "custodiante": "Custodiante",
                "escriturador": "Escriturador",
                "documentos_vinculados": 1,
            },
        }

        r = calcular_score_fii(oferta)

        assert r["decomposicao"]["qualidade_operacional"] == 100
        assert r["score_confianca"] > 0.45
