from __future__ import annotations

PRODUTO_NORMALIZADO = {
    "debênture": "debenture", "debentures": "debenture", "debêntures": "debenture",
    "debenture incentivada": "debenture", "debênture incentivada": "debenture",
    "debenture não incentivada": "debenture", "debênture não incentivada": "debenture",
    "certificados de recebíveis imobiliários": "cri",
    "certificado de recebível imobiliário": "cri",
    "certificados de recebíveis do agronegócio": "cra",
    "certificado de recebível do agronegócio": "cra",
    "recebíveis imobiliários": "cri", "recebíveis imobiliario": "cri",
    "recebíveis do agronegócio": "cra", "recebiveis do agronegocio": "cra",
    "recebiveis imobiliarios": "cri",
    "cotas de fii": "fii", "cota de fii": "fii",
    "cotas de fip": "fip", "cota de fip": "fip",
    "cotas de fiagro": "fiagro", "cota de fiagro": "fiagro",
    "cotas de fidc": "fidc", "cota de fidc": "fidc",
    "cotas de fif": "fif", "cota de fif": "fif",
    "cotas de fundos de infra": "fundos_de_infra",
    "notas comerciais": "nota_comercial", "nota comercial": "nota_comercial",
    "cédula de produto rural financeira": "cpr_financeira",
    "cedula de produto rural financeira": "cpr_financeira",
    "outros títulos de securitização": "securitizacao",
    "outros titulos de securitizacao": "securitizacao",
    "letra financeira": "letra_financeira",
    "cdb": "cdb", "lci": "lci", "lca": "lca",
}

LIQUIDEZ_POR_PRODUTO = {
    "cdb": 80, "lci": 70, "lca": 70,
    "debenture": 60, "cri": 50, "cra": 50,
    "fii": 40, "fip": 30, "fiagro": 30,
    "fidc": 20, "fif": 20, "fundos_de_infra": 30,
    "letra_financeira": 70, "nota_comercial": 50,
    "cpr_financeira": 30, "securitizacao": 40,
}


def normalizar_produto(nome: str) -> str:
    n = nome.lower().strip()
    for chave, valor in PRODUTO_NORMALIZADO.items():
        if chave in n:
            return valor
    return n.replace(" ", "_").replace(" - ", "_")
