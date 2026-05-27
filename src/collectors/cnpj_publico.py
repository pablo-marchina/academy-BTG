from __future__ import annotations

import asyncio
import re
from dataclasses import dataclass
from typing import Iterable

from src.config import settings

from ..models.raw import RawOffer
from .source_catalog import source_rank

BRASILAPI_CNPJ_URL = settings.brasilapi_cnpj_url


@dataclass(frozen=True)
class CadastroCNPJ:
    cnpj: str
    razao_social: str | None = None
    nome_fantasia: str | None = None
    situacao: str | None = None
    data_inicio_atividade: str | None = None
    natureza_juridica: str | None = None
    cnae_fiscal_descricao: str | None = None
    municipio: str | None = None
    uf: str | None = None
    endereco: str | None = None
    email: str | None = None
    telefone: str | None = None
    porte: str | None = None
    capital_social: float | None = None
    qsa: list[dict] | None = None
    cnaes_secundarios: list[dict] | None = None
    data_situacao_cadastral: str | None = None
    cep: str | None = None
    fonte: str = "brasilapi_cnpj"


async def coletar_cnpjs_publicos(
    ofertas: Iterable[RawOffer],
    *,
    timeout: float | None = None,
    max_retries: int | None = None,
    base_delay: float | None = None,
) -> dict[str, CadastroCNPJ]:
    timeout = timeout or settings.CNPJ_API_TIMEOUT
    max_retries = max_retries or settings.CNPJ_API_MAX_RETRIES
    base_delay = base_delay or settings.CNPJ_API_BACKOFF_BASE
    import httpx

    # extrair CNPJs do metadata das ofertas
    cnpjs_raw = set()
    for o in ofertas:
        meta = o.metadata or {}
        for chave in ("cnpj", "cnpj_emissor", "cnpj_fundo"):
            v = _normalizar_cnpj(meta.get(chave))
            if len(v) == 14:
                cnpjs_raw.add(v)

    cnpjs_norm = sorted(cnpjs_raw)
    if not cnpjs_norm:
        return {}

    resultado = {}
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        for cnpj in cnpjs_norm:
            for attempt in range(max_retries):
                try:
                    resp = await client.get(BRASILAPI_CNPJ_URL.format(cnpj=cnpj))
                    if resp.status_code == 429:
                        wait = base_delay * (2 ** attempt)
                        await asyncio.sleep(wait)
                        continue
                    if resp.status_code != 200:
                        break
                    cadastro = parse_brasilapi_cnpj(resp.json())
                    resultado[cnpj] = cadastro
                    break
                except Exception:
                    if attempt == max_retries - 1:
                        break
                    await asyncio.sleep(base_delay)
            await asyncio.sleep(0.3)
    return resultado


def enriquecer_ofertas_com_cnpj_publico(
    ofertas: Iterable[RawOffer],
    cadastros: dict[str, CadastroCNPJ],
) -> list[RawOffer]:
    enriquecidas = []
    for oferta in ofertas:
        meta = dict(oferta.metadata or {})
        cnpj = _normalizar_cnpj(meta.get("cnpj") or meta.get("cnpj_emissor") or meta.get("cnpj_fundo"))
        cadastro = cadastros.get(cnpj)
        if not cadastro:
            enriquecidas.append(oferta)
            continue
        campo_fontes = dict(meta.get("campo_fontes") or {})
        for campo, valor in {
            "cnpj": cadastro.cnpj,
            "razao_social_cnpj": cadastro.razao_social,
            "nome_fantasia": cadastro.nome_fantasia,
            "situacao_cadastral": cadastro.situacao,
            "data_inicio_atividade": cadastro.data_inicio_atividade,
            "natureza_juridica": cadastro.natureza_juridica,
            "cnae_fiscal_descricao": cadastro.cnae_fiscal_descricao,
            "municipio": cadastro.municipio,
            "uf": cadastro.uf,
            "endereco": cadastro.endereco,
            "email": cadastro.email,
            "telefone": cadastro.telefone,
            "porte": cadastro.porte,
            "capital_social": cadastro.capital_social,
            "qsa": cadastro.qsa,
            "cnaes_secundarios": cadastro.cnaes_secundarios,
            "data_situacao_cadastral": cadastro.data_situacao_cadastral,
            "cep": cadastro.cep,
        }.items():
            _set_meta(meta, campo_fontes, campo, valor, cadastro.fonte)
        meta["campo_fontes"] = campo_fontes
        fontes = list(meta.get("fontes_expandidas") or [])
        if cadastro.fonte not in fontes:
            fontes.append(cadastro.fonte)
        meta["fontes_expandidas"] = fontes
        oferta.metadata = meta
        enriquecidas.append(oferta)
    return enriquecidas


def parse_brasilapi_cnpj(payload: dict) -> CadastroCNPJ:
    logradouro = payload.get("logradouro")
    numero = payload.get("numero")
    complemento = payload.get("complemento")
    bairro = payload.get("bairro")
    municipio = payload.get("municipio")
    uf = payload.get("uf")
    endereco = ", ".join(str(p) for p in [logradouro, numero, complemento, bairro, municipio, uf] if p)
    telefone = payload.get("ddd_telefone_1") or payload.get("ddd_telefone_2")
    porte = payload.get("porte")
    capital_social = _parse_capital(payload.get("capital_social"))
    qsa = payload.get("qsa")
    cnaes_sec = payload.get("cnaes_secundarios")
    return CadastroCNPJ(
        cnpj=_normalizar_cnpj(payload.get("cnpj")),
        razao_social=payload.get("razao_social"),
        nome_fantasia=payload.get("nome_fantasia"),
        situacao=str(payload.get("situacao_cadastral")) if payload.get("situacao_cadastral") is not None else None,
        data_inicio_atividade=payload.get("data_inicio_atividade"),
        natureza_juridica=payload.get("natureza_juridica"),
        cnae_fiscal_descricao=payload.get("cnae_fiscal_descricao"),
        municipio=municipio,
        uf=uf,
        endereco=endereco or None,
        email=payload.get("email"),
        telefone=telefone,
        porte=porte,
        capital_social=capital_social,
        qsa=qsa if qsa else None,
        cnaes_secundarios=cnaes_sec if cnaes_sec else None,
        data_situacao_cadastral=payload.get("data_situacao_cadastral"),
        cep=payload.get("cep"),
    )


def _parse_capital(valor) -> float | None:
    if valor is None:
        return None
    try:
        return float(str(valor).replace(",", "."))
    except (ValueError, TypeError):
        return None


def _set_meta(meta: dict, campo_fontes: dict, campo: str, valor, fonte: str) -> None:
    if valor in (None, "", [], {}):
        return
    if meta.get(campo) in (None, "", [], {}):
        meta[campo] = valor
        campo_fontes[campo] = {
            "fonte": fonte,
            "source_rank": source_rank(fonte),
            "match_method": "cnpj_exato",
        }


def _normalizar_cnpj(valor) -> str:
    return re.sub(r"\D+", "", str(valor or ""))
