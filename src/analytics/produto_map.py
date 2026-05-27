from __future__ import annotations

import re
import unicodedata


PRODUTO_NORMALIZADO = {
    "debenture": "debenture",
    "debentures": "debenture",
    "debenture incentivada": "debenture",
    "debenture nao incentivada": "debenture",
    "certificados de recebiveis imobiliarios": "cri",
    "certificado de recebivel imobiliario": "cri",
    "recebiveis imobiliarios": "cri",
    "certificados de recebiveis do agronegocio": "cra",
    "certificado de recebivel do agronegocio": "cra",
    "recebiveis do agronegocio": "cra",
    "cotas de fundo de investimento imobiliario": "fii",
    "cota de fundo de investimento imobiliario": "fii",
    "fundo de investimento imobiliario": "fii",
    "cotas de fii": "fii",
    "cota de fii": "fii",
    "cotas de fip": "fip",
    "cota de fip": "fip",
    "cotas de fiagro": "fiagro",
    "cota de fiagro": "fiagro",
    "cotas de fidc": "fidc",
    "cota de fidc": "fidc",
    "cotas de fif": "fif",
    "cota de fif": "fif",
    "cotas de fundos de infra": "fundos_de_infra",
    "cotas": "fii",
    "notas comerciais": "nota_comercial",
    "nota comercial": "nota_comercial",
    "cedula de produto rural financeira": "cpr_financeira",
    "cpr fs": "cpr_financeira",
    "cpr-fs": "cpr_financeira",
    "outros titulos de securitizacao": "securitizacao",
    "letra financeira": "letra_financeira",
    "cdb": "cdb",
    "lci": "lci",
    "lca": "lca",
    "cra": "cra",
    "cri": "cri",
    "fii": "fii",
    "fip": "fip",
    "fidc": "fidc",
    "fiagro": "fiagro",
    "fif": "fif",
}

LIQUIDEZ_POR_PRODUTO = {
    "cdb": 80,
    "lci": 70,
    "lca": 70,
    "debenture": 60,
    "cri": 50,
    "cra": 50,
    "fii": 40,
    "fip": 30,
    "fiagro": 30,
    "fidc": 20,
    "fif": 20,
    "fundos_de_infra": 30,
    "letra_financeira": 70,
    "nota_comercial": 50,
    "cpr_financeira": 30,
    "securitizacao": 40,
}


def normalizar_produto(nome: str) -> str:
    n = _normalizar_texto(nome)
    for chave, valor in PRODUTO_NORMALIZADO.items():
        if chave in n:
            return valor
    return n.replace(" - ", "_").replace(" ", "_")


def _normalizar_texto(valor: str) -> str:
    texto = _corrigir_mojibake(str(valor or "")).casefold().strip()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(ch for ch in texto if not unicodedata.combining(ch))
    texto = re.sub(r"[^a-z0-9+\- ]+", " ", texto)
    return " ".join(texto.split())


def _corrigir_mojibake(texto: str) -> str:
    if not any(m in texto for m in ("Ã", "Â", "�", "ę")):
        return texto
    candidatos = [texto]
    for origem in ("latin1", "cp1252"):
        try:
            candidatos.append(texto.encode(origem).decode("utf-8"))
        except UnicodeError:
            pass
    candidatos = [c.replace("ę", "ê") for c in candidatos]
    return min(candidatos, key=lambda c: c.count("Ã") + c.count("Â") + c.count("�") + c.count("ę"))
