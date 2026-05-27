from __future__ import annotations

import logging
import re
import unicodedata
from dataclasses import dataclass
from html.parser import HTMLParser
from typing import Iterable

from ..models.raw import RawOffer
from .source_catalog import source_rank

logger = logging.getLogger(__name__)

CVM_FII_CADASTRO_URL = "https://sistemas.cvm.gov.br/asp/cvmwww/fundos/fidcadingl.asp"


@dataclass(frozen=True)
class CadastroFII:
    codigo_cvm: str
    nome: str
    administrador: str | None = None
    gestor: str | None = None
    constituido_em: str | None = None
    quantidade_cotas: float | None = None
    valor_cota: float | None = None
    url: str | None = None


class _CadastroParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._link = ""
        self._capturando_link = False
        self._celula = ""
        self._capturando_celula = False
        self.links: list[tuple[str, str]] = []
        self.celulas: list[str] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        attrs_dict = dict(attrs)
        if tag.lower() == "a" and attrs_dict.get("href", "").startswith("fidcadingl.asp?cdcvm="):
            self._capturando_link = True
            self._link = attrs_dict["href"]
        if tag.lower() == "td":
            self._capturando_celula = True
            self._celula = ""

    def handle_data(self, data: str) -> None:
        if self._capturando_link:
            texto = _limpar(data)
            if texto:
                self.links.append((self._link, texto))
        if self._capturando_celula:
            self._celula += data

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() == "a":
            self._capturando_link = False
            self._link = ""
        if tag.lower() == "td" and self._capturando_celula:
            texto = _limpar(self._celula)
            if texto:
                self.celulas.append(texto)
            self._capturando_celula = False
            self._celula = ""


async def coletar_cadastro_fii_por_nomes(
    nomes: Iterable[str],
    *,
    timeout: float = 20.0,
) -> dict[str, CadastroFII]:
    import httpx

    nomes_norm = {_normalizar_nome(n) for n in nomes if n}
    if not nomes_norm:
        return {}

    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        resp = await client.get(CVM_FII_CADASTRO_URL)
        resp.raise_for_status()
        resp.encoding = "iso-8859-1"
        indice = parse_cadastro_fii_indice(resp.text)
        matches = {
            nome_norm: codigo
            for nome_norm, codigo in indice.items()
            if _match_nome_forte(nome_norm, nomes_norm)
        }
        resultado: dict[str, CadastroFII] = {}
        for nome_norm, codigo in matches.items():
            try:
                detalhe = await client.get(CVM_FII_CADASTRO_URL, params={"cdcvm": codigo})
                detalhe.raise_for_status()
                detalhe.encoding = "iso-8859-1"
                cadastro = parse_cadastro_fii_detalhe(detalhe.text, codigo)
                resultado[nome_norm] = cadastro
            except Exception as e:
                logger.warning("[CVM FII cadastro] Falha no detalhe %s: %s", codigo, e)
        return resultado


def enriquecer_ofertas_com_cadastro_fii(
    ofertas: Iterable[RawOffer],
    cadastros: dict[str, CadastroFII],
) -> list[RawOffer]:
    enriquecidas = []
    for oferta in ofertas:
        if not _is_fii(oferta):
            enriquecidas.append(oferta)
            continue
        cadastro = cadastros.get(_normalizar_nome(oferta.emissor))
        if not cadastro:
            enriquecidas.append(oferta)
            continue
        meta = dict(oferta.metadata or {})
        campo_fontes = dict(meta.get("campo_fontes") or {})
        _set_meta(meta, campo_fontes, "administrador", cadastro.administrador)
        _set_meta(meta, campo_fontes, "gestor", cadastro.gestor)
        _set_meta(meta, campo_fontes, "constituido_em", cadastro.constituido_em)
        _set_meta(meta, campo_fontes, "quantidade_cotas", cadastro.quantidade_cotas)
        _set_meta(meta, campo_fontes, "valor_cota_cadastro", cadastro.valor_cota)
        meta["cvm_fii_cadastro_codigo"] = cadastro.codigo_cvm
        meta["cvm_fii_cadastro_url"] = cadastro.url
        meta["campo_fontes"] = campo_fontes
        fontes = list(meta.get("fontes_expandidas") or [])
        if "cvm_fii_cadastro" not in fontes:
            fontes.append("cvm_fii_cadastro")
        meta["fontes_expandidas"] = fontes
        oferta.metadata = meta
        enriquecidas.append(oferta)
    return enriquecidas


def parse_cadastro_fii_indice(html: str) -> dict[str, str]:
    parser = _CadastroParser()
    parser.feed(html)
    resultado = {}
    for href, nome in parser.links:
        match = re.search(r"cdcvm=(\d+)", href)
        if match and nome:
            resultado[_normalizar_nome(nome)] = match.group(1)
    return resultado


def parse_cadastro_fii_detalhe(html: str, codigo_cvm: str) -> CadastroFII:
    parser = _CadastroParser()
    parser.feed(html)
    dados = {}
    celulas = parser.celulas
    for i, celula in enumerate(celulas[:-2]):
        if celulas[i + 1] == ":":
            dados[_normalizar_label(celula)] = celulas[i + 2]
    nome = dados.get("name") or dados.get("nome") or ""
    return CadastroFII(
        codigo_cvm=codigo_cvm,
        nome=nome,
        administrador=dados.get("managing_institution") or dados.get("instituicao_administradora"),
        gestor=dados.get("manager") or dados.get("gestor"),
        constituido_em=dados.get("established_on") or dados.get("constituido_em"),
        quantidade_cotas=_parse_float(dados.get("number_of_shares")),
        valor_cota=_parse_float(dados.get("value_of_each_share")),
        url=f"{CVM_FII_CADASTRO_URL}?cdcvm={codigo_cvm}",
    )


def _set_meta(meta: dict, campo_fontes: dict, campo: str, valor) -> None:
    if valor in (None, "", [], {}):
        return
    if meta.get(campo) in (None, "", [], {}) or _valor_generico(meta.get(campo)):
        meta[campo] = valor
        campo_fontes[campo] = {
            "fonte": "cvm_fii_cadastro",
            "source_rank": source_rank("cvm_fii_cadastro"),
            "match_method": "nome_exato_cvm_fii",
        }


def _is_fii(oferta: RawOffer) -> bool:
    return str(oferta.produto or "").lower() in {"fii", "cotas_de_fii", "cotas de fii"}


def _match_nome_forte(nome_indice: str, nomes_ofertas: set[str]) -> bool:
    return any(nome_indice == nome or nome_indice in nome or nome in nome_indice for nome in nomes_ofertas)


def _normalizar_nome(valor: str | None) -> str:
    texto = unicodedata.normalize("NFKD", _limpar(valor).lower())
    texto = "".join(ch for ch in texto if not unicodedata.combining(ch))
    texto = re.sub(r"[^a-z0-9]+", " ", texto)
    return re.sub(r"\s+", " ", texto).strip()


def _normalizar_label(valor: str | None) -> str:
    texto = _normalizar_nome(valor).replace(" ", "_")
    return texto


def _limpar(valor: str | None) -> str:
    return " ".join(str(valor or "").replace("\xa0", " ").split())


def _parse_float(valor: str | None) -> float | None:
    texto = _limpar(valor)
    if not texto:
        return None
    try:
        return float(texto.replace(".", "").replace(",", "."))
    except ValueError:
        return None


def _valor_generico(valor) -> bool:
    return str(valor or "").strip().lower() in {"fiduciario", "fiduciário", "de recursos", "administrador", "gestor"}
