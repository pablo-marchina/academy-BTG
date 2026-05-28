from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SourceDefinition:
    id: str
    categoria: str
    prioridade: int
    materializa_oferta: bool = True


SOURCE_CATALOG: dict[str, SourceDefinition] = {
    "cvm_sre_documento": SourceDefinition("cvm_sre_documento", "documento_oficial", 10),
    "cvm_sre": SourceDefinition("cvm_sre", "oficial_regulatoria", 20),
    "cvm_resolucao160": SourceDefinition("cvm_resolucao160", "oficial_regulatoria", 30),
    "cvm_oferta": SourceDefinition("cvm_oferta", "oficial_regulatoria", 30),
    "cvm": SourceDefinition("cvm", "oficial_regulatoria", 40),
    "cvm_ipe": SourceDefinition("cvm_ipe", "oficial_regulatoria", 40),
    "cvm_dfp": SourceDefinition("cvm_dfp", "oficial_regulatoria", 38, materializa_oferta=False),
    "cvm_fii_cadastro": SourceDefinition("cvm_fii_cadastro", "oficial_regulatoria", 35),
    "anbima": SourceDefinition("anbima", "oficial_mercado", 25),
    "b3_publica": SourceDefinition("b3_publica", "oficial_mercado", 45),
    "fundamentus:fii": SourceDefinition("fundamentus:fii", "mercado_gratuito_auditavel", 80),
    "fundamentus:fii_resultado": SourceDefinition("fundamentus:fii_resultado", "mercado_gratuito_auditavel", 80),
    "yahoo_finance": SourceDefinition("yahoo_finance", "mercado_gratuito_auditavel", 85, materializa_oferta=False),
    "brasilapi_cnpj": SourceDefinition("brasilapi_cnpj", "cadastro_publico", 70),
    "ri_empresas": SourceDefinition("ri_empresas", "emissor_publico", 90, materializa_oferta=False),
    "rating_agencies": SourceDefinition("rating_agencies", "rating_publico", 90, materializa_oferta=False),
    "securitizadoras": SourceDefinition("securitizadoras", "emissor_publico", 95),
    "btg_api": SourceDefinition("btg_api", "plataforma_publica", 100),
    "xp_api": SourceDefinition("xp_api", "plataforma_publica", 100),
    "genial_api": SourceDefinition("genial_api", "plataforma_publica", 100),
    "btg_jina": SourceDefinition("btg_jina", "plataforma_publica", 110),
    "xp_jina": SourceDefinition("xp_jina", "plataforma_publica", 110),
    "genial_jina": SourceDefinition("genial_jina", "plataforma_publica", 110),
    "btg_html": SourceDefinition("btg_html", "plataforma_publica", 120),
    "xp_html": SourceDefinition("xp_html", "plataforma_publica", 120),
    "genial_html": SourceDefinition("genial_html", "plataforma_publica", 120),
    "calculo_derivado": SourceDefinition("calculo_derivado", "derivado_auditavel", 900, materializa_oferta=False),
}


def source_rank(fonte: str | None) -> int:
    if not fonte:
        return 999
    fonte = str(fonte)
    if fonte.startswith("securitizadora_"):
        return SOURCE_CATALOG["securitizadoras"].prioridade
    if fonte.startswith("ri_"):
        return SOURCE_CATALOG["ri_empresas"].prioridade
    if fonte.startswith("rating_"):
        return SOURCE_CATALOG["rating_agencies"].prioridade
    return SOURCE_CATALOG.get(fonte, SourceDefinition(fonte, "desconhecida", 999)).prioridade


def source_category(fonte: str | None) -> str:
    if not fonte:
        return "desconhecida"
    fonte = str(fonte)
    if fonte.startswith("securitizadora_"):
        return SOURCE_CATALOG["securitizadoras"].categoria
    if fonte.startswith("ri_"):
        return SOURCE_CATALOG["ri_empresas"].categoria
    if fonte.startswith("rating_"):
        return SOURCE_CATALOG["rating_agencies"].categoria
    return SOURCE_CATALOG.get(fonte, SourceDefinition(fonte, "desconhecida", 999)).categoria
