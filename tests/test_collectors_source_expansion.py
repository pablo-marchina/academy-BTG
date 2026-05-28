from __future__ import annotations


def test_source_catalog_prioriza_documento_oficial_sobre_plataforma():
    from src.collectors.source_catalog import source_category, source_rank

    assert source_rank("cvm_sre_documento") < source_rank("cvm_resolucao160")
    assert source_rank("cvm_resolucao160") < source_rank("btg_jina")
    assert source_category("xp_api") == "plataforma_publica"
    assert source_category("securitizadora_true") == "emissor_publico"


def test_pipeline_materializa_securitizadora_com_evidencia_publica():
    from src.collectors.pipeline import CollectionPipeline

    ofertas = CollectionPipeline._ofertas_securitizadoras(
        [
            {
                "fonte": "securitizadora_true",
                "emissor": "CRI Teste",
                "produto": "cri",
                "indexador": "IPCA+",
                "taxa_raw": "IPCA + 8,00%",
                "metadata": {"texto": "CRI Teste IPCA + 8,00% em pagina publica", "url": "https://exemplo.test"},
            },
            {
                "fonte": "securitizadora_true",
                "emissor": "",
                "produto": "outro",
                "metadata": {"texto": "texto sem oferta"},
            },
        ]
    )

    assert len(ofertas) == 1
    assert ofertas[0].fonte == "securitizadora_true"
    assert ofertas[0].produto == "cri"
    assert ofertas[0].metadata["materializacao"] == "fonte_complementar_publica"


def test_relatorio_expansao_conta_campos_por_fonte():
    from src.collectors.pipeline import CollectionPipeline
    from src.models.raw import RawOffer

    relatorio = CollectionPipeline._relatorio_expansao(
        [
            RawOffer(fonte="cvm_sre", produto="debenture", emissor="Empresa A"),
            RawOffer(fonte="securitizadora_true", produto="cri", emissor="CRI A", taxa_raw="IPCA + 8,00%"),
        ],
        [],
        [],
    )

    assert relatorio["ofertas_por_fonte"]["cvm_sre"] == 1
    assert relatorio["ofertas_por_categoria"]["emissor_publico"] == 1
    assert relatorio["campos_preenchidos_por_fonte"]["securitizadora_true"]["taxa_raw"] == 1


def test_jina_scraper_descarta_conteudo_educacional_e_preserva_oferta():
    from src.collectors.jina_scraper import JinaScraper

    texto = "\n".join(
        [
            "CDB (Certificado de Deposito Bancario) e um tipo de investimento emitido por bancos.",
            "Depende do perfil do investidor. LCIs sao isentas de imposto de renda.",
            "Oferta publica de FII ABCD11 com preco de emissao R$ 100,00 e periodo de reserva aberto.",
            "Debenture Empresa X IPCA + 7,50% a.a. vencimento 2032.",
        ]
    )

    ofertas = JinaScraper()._parse_markdown(texto, "XP Investimentos", "xp")

    assert len(ofertas) == 2
    assert {oferta.produto for oferta in ofertas} == {"fii", "debenture"}
    assert all(oferta.metadata["materializacao"] == "jina_reader_linha_filtrada" for oferta in ofertas)
