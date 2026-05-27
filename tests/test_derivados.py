from __future__ import annotations

import pytest


def test_deriva_pvp_com_formula_e_nao_observado():
    from src.analytics.derivados import derivar_oferta_dict

    oferta = derivar_oferta_dict(
        {
            "produto": "fii",
            "preco_tela": 95.0,
            "metadata": {
                "patrimonio_liquido": 1_000_000_000,
                "numero_cotas": 10_000_000,
                "campo_fontes": {
                    "patrimonio_liquido": {"fonte": "cvm_informe_mensal_fii", "source_rank": 40},
                    "numero_cotas": {"fonte": "cvm_informe_mensal_fii", "source_rank": 40},
                    "preco_tela": {"fonte": "b3_publica", "source_rank": 55},
                },
            },
        }
    )

    derivados = oferta["metadata"]["derivados"]
    assert derivados["valor_patrimonial_por_cota"]["valor"] == 100
    assert derivados["p_vp"]["valor"] == pytest.approx(0.95)
    assert derivados["p_vp"]["observed"] is False
    assert derivados["p_vp"]["formula"] == "preco_tela / valor_patrimonial_por_cota"


def test_derivado_nao_sobrescreve_observado_forte_e_registra_conflito():
    from src.analytics.derivados import derivar_oferta_dict

    oferta = derivar_oferta_dict(
        {
            "produto": "fii",
            "preco_tela": 95.0,
            "p_vp": 0.80,
            "metadata": {
                "patrimonio_liquido": 1_000_000_000,
                "numero_cotas": 10_000_000,
            },
        }
    )

    assert oferta["p_vp"] == 0.80
    assert any(c["campo"] == "p_vp" for c in oferta["metadata"]["conflitos"])


def test_deriva_volume_preco_prazo_e_taxa_liquida():
    from src.analytics.derivados import derivar_oferta_dict

    oferta = derivar_oferta_dict(
        {
            "produto": "debenture",
            "taxa_cdi": 12.0,
            "vencimento": "2028-05-26",
            "metadata": {
                "valor_total": 250_000_000,
                "valor_nominal": 1000,
                "inicio_reserva": "2026-05-01",
                "fim_reserva": "2026-05-10",
                "data_base": "2026-05-26",
                "series": [{"quantidadeAtivos": 1000}, {"quantidadeAtivos": 2500}],
            },
        }
    )

    assert oferta["volume_mm"] == 250
    assert oferta["preco_oferta"] == 1000
    assert oferta["quantidade_total"] == 3500
    assert oferta["prazo_reserva_dias"] == 9
    assert oferta["metadata"]["derivados"]["taxa_liquida"]["valor"] == pytest.approx(9.9)


def test_complementos_usam_derivados_para_preencher_area():
    from src.analytics.complementos import gerar_complementos_universais
    from src.analytics.derivados import derivar_oferta_db
    from src.db.models import Oferta

    oferta = Oferta(
        id="der-comp",
        codigo="DERCOMP",
        fonte="cvm_sre",
        produto="fii",
        emissor="Fundo Teste",
        preco_tela=95.0,
        metadata_json={"patrimonio_liquido": 1_000_000_000, "numero_cotas": 10_000_000},
    )

    derivar_oferta_db(oferta, {})
    gerar_complementos_universais([oferta], {})
    campo = oferta.metadata_json["complementos"]["campos"]["p_vp"]

    assert campo["status"] == "derivado"
    assert campo["observed"] is False
    assert campo["formula"] == "preco_tela / valor_patrimonial_por_cota"


def test_derivados_usam_insumos_observados_de_pdf():
    from src.analytics.derivados import derivar_oferta_dict

    oferta = derivar_oferta_dict(
        {
            "produto": "fii",
            "preco_tela": 98.0,
            "metadata": {
                "valor_total": 250_000_000,
                "valor_nominal": 100,
                "patrimonio_liquido": 1_000_000_000,
                "numero_cotas": 10_000_000,
                "inicio_reserva": "2026-05-01",
                "fim_reserva": "2026-05-10",
                "campo_fontes": {
                    "valor_total": {"fonte": "cvm_sre_documento", "status": "observado", "source_rank": 10},
                    "valor_nominal": {"fonte": "cvm_sre_documento", "status": "observado", "source_rank": 10},
                    "patrimonio_liquido": {"fonte": "cvm_sre_documento", "status": "observado", "source_rank": 10},
                    "numero_cotas": {"fonte": "cvm_sre_documento", "status": "observado", "source_rank": 10},
                },
            },
        }
    )

    derivados = oferta["metadata"]["derivados"]
    assert derivados["volume_mm"]["valor"] == 250
    assert derivados["preco_oferta"]["valor"] == 100
    assert derivados["valor_patrimonial_por_cota"]["valor"] == 100
    assert derivados["p_vp"]["valor"] == pytest.approx(0.98)
    assert derivados["prazo_reserva_dias"]["valor"] == 9
    assert derivados["p_vp"]["fontes_insumos"]["valor_patrimonial_por_cota"]["fonte"] == "calculo_derivado"
