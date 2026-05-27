from __future__ import annotations


def test_classificador_identifica_tipos_minimos():
    from src.extractors.documentos_pdf import classificar_documento

    assert classificar_documento({"nome_arquivo": "lamina da oferta.pdf"}) == "lamina"
    assert classificar_documento({"nome_arquivo": "prospecto definitivo.pdf"}) == "prospecto"
    assert classificar_documento({"nome_arquivo": "anuncio de inicio.pdf"}) == "anuncio_inicio"
    assert classificar_documento({"nome_arquivo": "regulamento.pdf"}) == "regulamento"
    assert classificar_documento({"nome_arquivo": "comunicado ao mercado.pdf"}) == "comunicado"


def test_seletor_encontra_pagina_relevante_apos_pagina_50():
    from src.extractors.documentos_pdf import paginas_relevantes

    paginas = [{"pagina": i, "texto": "texto comum"} for i in range(1, 121)]
    paginas[-1]["texto"] = "Cronograma da oferta com periodo de reserva e liquidacao"

    selecionadas = paginas_relevantes(paginas, tipo_documento="prospecto", lacunas={"cronograma"}, limite=10)
    numeros = [p["pagina"] for p in selecionadas]

    assert 120 in numeros


def test_texto_das_paginas_preserva_numero_da_pagina():
    from src.extractors.documentos_pdf import texto_das_paginas

    texto = texto_das_paginas([{"pagina": 120, "texto": "taxa di + 1,25%"}])

    assert "PAGINA 120" in texto
    assert "taxa di" in texto


def test_extracao_heuristica_pdf_captura_insumos_derivaveis():
    from src.extractors.structured import _extrair_heuristico

    texto = """
    Fundo de Investimento Imobiliario
    Codigo de negociacao na B3: TEST11
    Valor total da oferta: R$ 250,5 milhoes
    Valor nominal unitario: R$ 100,00
    Quantidade de cotas: 2.505.000
    Patrimonio liquido: R$ 1,2 bilhoes
    Valor patrimonial por cota: R$ 105,50
    Inicio do periodo de reserva: 01/05/2026
    Fim do periodo de reserva: 10/05/2026
    Liquidacao: 15/05/2026
    Garantias: alienacao fiduciaria dos recebiveis
    Lastro: recebiveis imobiliarios performados
    Destinacao dos recursos: aquisicao de ativos imobiliarios
    """

    extraido = _extrair_heuristico(texto, "prospecto.pdf")

    assert extraido.ticker == "TEST11"
    assert float(extraido.valor_total) == 250_500_000
    assert float(extraido.valor_nominal) == 100
    assert float(extraido.quantidade_total) == 2_505_000
    assert float(extraido.patrimonio_liquido) == 1_200_000_000
    assert float(extraido.valor_patrimonial_por_cota) == 105.5
    assert extraido.inicio_reserva == "2026-05-01"
    assert extraido.fim_reserva == "2026-05-10"
    assert extraido.liquidacao == "2026-05-15"
    assert "recebiveis" in extraido.lastro.lower()


def test_merge_pdf_persiste_campos_em_metadata_e_fontes():
    from src.agents.documentos import _merge_extracoes_nas_ofertas

    state = {
        "ofertas": [{"codigo": "OF1", "emissor": "Fundo Teste", "produto": "fii", "metadata": {}}],
        "documentos": [
            {
                "id": "DOC1",
                "codigo_oferta": "OF1",
                "fonte": "cvm_sre",
                "caminho_local": "prospecto.pdf",
            }
        ],
    }
    extracoes = [
        {
            "caminho_pdf": "prospecto.pdf",
            "extraido": {
                "valor_total": 250_000_000,
                "patrimonio_liquido": 1_000_000_000,
                "numero_cotas": 10_000_000,
                "confidence_score": 0.9,
            },
            "evidencias": {
                "valor_total": {"pagina": 120, "trecho": "Valor total da oferta R$ 250.000.000,00"}
            },
        }
    ]

    _merge_extracoes_nas_ofertas(state, extracoes)
    metadata = state["ofertas"][0]["metadata"]

    assert metadata["valor_total"] == 250_000_000
    assert metadata["patrimonio_liquido"] == 1_000_000_000
    assert metadata["campo_fontes"]["valor_total"]["pagina"] == 120
    assert metadata["campo_fontes"]["valor_total"]["status"] == "observado"
