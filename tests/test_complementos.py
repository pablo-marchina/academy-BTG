from __future__ import annotations


def test_complementos_universais_para_todas_as_ofertas():
    from src.analytics.complementos import AREAS_BASE, gerar_complementos_universais, resumo_complementos
    from src.db.models import Oferta

    ofertas = [
        Oferta(id="comp-1", codigo="COMP1", fonte="cvm_sre", produto="debenture", emissor="Empresa A", indexador="CDI"),
        Oferta(id="comp-2", codigo="COMP2", fonte="cvm_resolucao160", produto="cri", emissor="Empresa B"),
    ]

    atualizadas = gerar_complementos_universais(ofertas, {"selic_atual": 14.5, "ipca_12m": 4.39})
    resumo = resumo_complementos(ofertas)

    assert atualizadas == 2
    assert resumo["percentual_ofertas_com_complemento"] == 1.0
    assert 0 < resumo["percentual_areas_completas"] <= 1.0
    assert all(o.metadata_json["tem_complemento"] for o in ofertas)
    for oferta in ofertas:
        areas = oferta.metadata_json["complementos"]["areas"]
        assert set(AREAS_BASE).issubset(areas)
        assert all(area["campos"] for area in areas.values())


def test_complemento_inferido_nao_finge_observacao():
    from src.analytics.complementos import gerar_complementos_universais
    from src.db.models import Oferta

    oferta = Oferta(id="comp-3", codigo="COMP3", fonte="cvm", produto="cri", emissor="Empresa C")

    gerar_complementos_universais([oferta], {"ipca_12m": 4.39})
    campos = oferta.metadata_json["complementos"]["campos"]

    assert campos["benchmark_contextual"]["observed"] is False
    assert campos["benchmark_contextual"]["status"] == "inferido_contextual"
    assert campos["emissor"]["observed"] is True


def test_complemento_tem_auditoria_em_todos_os_campos():
    from src.analytics.complementos import gerar_complementos_universais
    from src.db.models import Oferta

    oferta = Oferta(id="comp-4", codigo="COMP4", fonte="cvm", produto="debenture")

    gerar_complementos_universais([oferta], {"selic_atual": 14.5})
    complemento = oferta.metadata_json["complementos"]

    assert 0 <= complemento["metricas"]["percentual_areas_completas"] <= 1.0
    for area in complemento["areas"].values():
        for campo in area["campos"].values():
            assert set(campo) >= {
                "valor",
                "status",
                "fonte",
                "evidencia",
                "match_method",
                "match_confidence",
                "observed",
                "motivo",
            }
            assert campo["valor"] not in (None, "", [], {})


def test_campo_critico_sem_evidencia_nao_vira_observado():
    from src.analytics.complementos import gerar_complementos_universais
    from src.db.models import Oferta

    oferta = Oferta(id="comp-5", codigo="COMP5", fonte="cvm", produto="cri", emissor="Empresa C")

    gerar_complementos_universais([oferta], {"ipca_12m": 4.39})
    taxa = oferta.metadata_json["complementos"]["campos"]["taxa_raw"]

    assert taxa["observed"] is False
    assert taxa["status"] == "indisponivel"


def test_fii_sem_ticker_tem_area_fii_completa():
    from src.analytics.complementos import gerar_complementos_universais
    from src.db.models import Oferta

    oferta = Oferta(id="comp-6", codigo="COMP6", fonte="cvm", produto="fii", emissor="Fundo X")

    gerar_complementos_universais([oferta], {})
    area = oferta.metadata_json["complementos"]["areas"]["fii_indicadores"]

    assert area["status"] == "vazia"
    assert area["campos"]["ticker"]["status"] == "indisponivel"
    assert area["campos"]["ticker"]["observed"] is False
