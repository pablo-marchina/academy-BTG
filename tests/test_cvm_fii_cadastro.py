from __future__ import annotations


def test_parse_cadastro_fii_indice_e_detalhe():
    from src.collectors.cvm_fii_cadastro import parse_cadastro_fii_detalhe, parse_cadastro_fii_indice

    indice_html = """
    <a href=fidcadingl.asp?cdcvm=326091>
    FIBRA SJDI FUNDO DE INVESTIMENTO IMOBILIARIO RESPONSABILIDADE LIMITADA</a>
    """
    detalhe_html = """
    <table>
      <tr><td><b> NAME </b></td><td><b>:</b></td><td>FIBRA SJDI FUNDO DE INVESTIMENTO IMOBILIARIO RESPONSABILIDADE LIMITADA</td></tr>
      <tr><td><b> MANAGING INSTITUTION </b></td><td><b>:</b></td><td>OLIVEIRA TRUST DTVM S.A.</td></tr>
      <tr><td><b>MANAGER</b></td><td><b>:</b></td><td>ALEXANDRE LODI DE OLIVEIRA</td></tr>
      <tr><td><b>NUMBER OF SHARES</b></td><td><b>:</b></td><td>0.00</td></tr>
      <tr><td><b> VALUE OF EACH SHARE</b></td><td><b>:</b></td><td>0.00</td></tr>
    </table>
    """

    indice = parse_cadastro_fii_indice(indice_html)
    detalhe = parse_cadastro_fii_detalhe(detalhe_html, indice[next(iter(indice))])

    assert indice["fibra sjdi fundo de investimento imobiliario responsabilidade limitada"] == "326091"
    assert detalhe.administrador == "OLIVEIRA TRUST DTVM S.A."
    assert detalhe.gestor == "ALEXANDRE LODI DE OLIVEIRA"
    assert detalhe.quantidade_cotas == 0
    assert detalhe.valor_cota == 0


def test_enriquecer_oferta_fii_com_cadastro_cvm_substitui_generico():
    from src.collectors.cvm_fii_cadastro import CadastroFII, enriquecer_ofertas_com_cadastro_fii
    from src.models.raw import RawOffer

    oferta = RawOffer(
        fonte="cvm_sre",
        produto="fii",
        codigo="CVM/SRE/AUT/FII/PRI/2026/162",
        emissor="FIBRA SJDI FUNDO DE INVESTIMENTO IMOBILIÁRIO RESPONSABILIDADE LIMITADA",
        metadata={"administrador": "fiduciário", "gestor": "de recursos"},
    )
    cadastros = {
        "fibra sjdi fundo de investimento imobiliario responsabilidade limitada": CadastroFII(
            codigo_cvm="326091",
            nome="FIBRA SJDI FUNDO DE INVESTIMENTO IMOBILIARIO RESPONSABILIDADE LIMITADA",
            administrador="OLIVEIRA TRUST DTVM S.A.",
            gestor="ALEXANDRE LODI DE OLIVEIRA",
        )
    }

    enriquecida = enriquecer_ofertas_com_cadastro_fii([oferta], cadastros)[0]

    assert enriquecida.metadata["administrador"] == "OLIVEIRA TRUST DTVM S.A."
    assert enriquecida.metadata["gestor"] == "ALEXANDRE LODI DE OLIVEIRA"
    assert enriquecida.metadata["campo_fontes"]["administrador"]["fonte"] == "cvm_fii_cadastro"


def test_cvm_sre_extrai_participantes_e_inf_oferta_fii():
    from src.collectors.cvm_sre import CVMSRECollector

    detalhe = {
        "informacoesGerais": {
            "numeroRegistro": "CVM/SRE/AUT/FII/PRI/2026/162",
            "nomeValorMobiliario": "Cotas de FII",
            "valorTotalInicial": "110.000.000,0000",
            "data": "22/05/2026",
            "nomeTipoRequerimento": "OPD Aut Profissional - sem bookbuilding",
            "status": "Registro Concedido",
        },
        "tipoOfertaRequerimento": "PRIMARIA",
        "grupos": [
            {
                "series": [
                    {
                        "loteInicial": {
                            "valorMobiliario": "Cotas Seniores",
                            "loteBase": {
                                "quantidadeAtivos": "107.825,0000",
                                "valorNominal": "1.000,0000",
                                "valorTotal": "107.825.000,0000",
                            },
                            "camposCadastrados": [],
                        },
                        "numeroRegistro": "CVM/SRE/AUT/FII/PRI/2026/162",
                    }
                ]
            }
        ],
    }
    participantes = [
        {"razaoSocial": "M7 IB SOLUCOES FINANCEIRAS LTDA", "cnpjInstituicao": "60.391.854/0001-78", "tipo": "COORDENADOR"},
        {
            "razaoSocial": "FIBRA SJDI FUNDO DE INVESTIMENTO IMOBILIÁRIO RESPONSABILIDADE LIMITADA",
            "cnpjInstituicao": "66.629.246/0001-35",
            "tipo": "EMISSOR",
        },
    ]
    inf_oferta = [
        {"campoNome": "Administrador", "valor": "OLIVEIRA TRUST DISTRIBUIDORA DE TÍTULOS E VALORES MOBILIÁRIOS S.A"},
        {"campoNome": "Gestor", "valor": "FIBRA ADMINISTRADORA DE CARTEIRA DE VALORES MOBILIÁRIOS LTDA"},
        {"campoNome": "Escriturador", "valor": "OLIVEIRA TRUST DISTRIBUIDORA DE TÍTULOS E VALORES MOBILIÁRIOS S.A"},
        {"campoNome": "Custodiante", "valor": "OLIVEIRA TRUST DISTRIBUIDORA DE TÍTULOS E VALORES MOBILIÁRIOS S.A"},
        {"campoNome": "Regime de distribuição", "valor": "Melhores Esforços"},
    ]

    oferta = CVMSRECollector()._detalhe_para_oferta(detalhe, "26414", "", participantes, inf_oferta, {}, {})

    assert oferta.coordenador == "M7 IB SOLUCOES FINANCEIRAS LTDA"
    assert oferta.volume_mm == 110
    assert oferta.metadata["cnpj"] == "66.629.246/0001-35"
    assert oferta.metadata["administrador"].startswith("OLIVEIRA TRUST")
    assert oferta.metadata["gestor"].startswith("FIBRA ADMINISTRADORA")
    assert oferta.metadata["escriturador"].startswith("OLIVEIRA TRUST")
    assert oferta.metadata["custodiante"].startswith("OLIVEIRA TRUST")
    assert oferta.metadata["preco_oferta"] == 1000
    assert oferta.metadata["quantidade_total"] == 107825


def test_brasilapi_cnpj_parser_e_enriquecimento():
    from src.collectors.cnpj_publico import (
        CadastroCNPJ,
        enriquecer_ofertas_com_cnpj_publico,
        parse_brasilapi_cnpj,
    )
    from src.models.raw import RawOffer

    payload = {
        "cnpj": "66629246000135",
        "razao_social": "FIBRA SJDI FUNDO DE INVESTIMENTO IMOBILIARIO RESPONSABILIDADE LIMITADA",
        "situacao_cadastral": 2,
        "data_inicio_atividade": "2026-05-06",
        "natureza_juridica": "Clube/Fundo de Investimento",
        "cnae_fiscal_descricao": "Fundos de investimento imobiliários",
        "municipio": "RIO DE JANEIRO",
        "uf": "RJ",
        "logradouro": "DAS AMERICAS",
        "numero": "3434",
        "bairro": "BARRA DA TIJUCA",
    }
    cadastro = parse_brasilapi_cnpj(payload)
    oferta = RawOffer(
        fonte="cvm_sre",
        produto="fii",
        emissor=payload["razao_social"],
        metadata={"cnpj": "66.629.246/0001-35"},
    )

    enriquecida = enriquecer_ofertas_com_cnpj_publico([oferta], {cadastro.cnpj: cadastro})[0]

    assert enriquecida.metadata["razao_social_cnpj"] == payload["razao_social"]
    assert enriquecida.metadata["natureza_juridica"] == "Clube/Fundo de Investimento"
    assert enriquecida.metadata["cnae_fiscal_descricao"] == "Fundos de investimento imobiliários"
    assert enriquecida.metadata["uf"] == "RJ"
    assert enriquecida.metadata["campo_fontes"]["uf"]["fonte"] == "brasilapi_cnpj"
