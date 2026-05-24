from __future__ import annotations

import logging
from pathlib import Path
from typing import List, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from ..config import settings
from ..models.extracted import ExtracaoResult
from .prospecto import amostrar_texto, extrair_paginas_pdf, extrair_texto_pdf
from .schema import ProspectoEssencial, avaliar_completeza, validar_campo


def _parse_int(v) -> Optional[int]:
    if v is None:
        return None
    try:
        return int(round(float(str(v).strip())))
    except (ValueError, TypeError):
        return None


def _parse_float(v) -> Optional[float]:
    if v is None:
        return None
    try:
        return float(str(v).strip())
    except (ValueError, TypeError):
        return None


def _parse_bool(v) -> Optional[bool]:
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    s = str(v).strip().lower()
    if s in ("true", "1", "yes", "sim"):
        return True
    if s in ("false", "0", "no", "nao", "não"):
        return False
    return None


def _parse_volume_mm(v) -> Optional[float]:
    if v is None:
        return None
    if isinstance(v, (int, float)):
        return float(v) * 1e6
    s = str(v).strip().replace(" ", "")
    if not s:
        return None
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    try:
        return round(float(s), 2) * 1e6
    except (ValueError, TypeError):
        return None

logger = logging.getLogger(__name__)

PROMPT_SECAO2 = """Você é um especialista em prospectos de ofertas primárias de renda fixa brasileiras.
Foque na seção "Principais Características da Oferta" (máximo 15 páginas) ou na "Lâmina da Oferta".

Extraia APENAS estes 14 campos:
- emissor: nome da empresa
- produto: tipo (debenture, cri, cra, cdb, lci, lca)
- indexador: CDI, IPCA, PRE, SELIC
- taxa_raw: texto original da taxa (ex: "CDI + 1,35% a.a.")
- spread_bps: spread em pontos-base (ex: 135 para 1,35%)
- vencimento: data AAAA-MM-DD
- prazo_meses: prazo em meses
- rating: AAA, AA+, A-, BBB+ etc (deixe vazio se não achar)
- garantia: real, fidejussoria, flutuante, quirografaria
- coordenador: banco coordenador
- volume_mm: volume em R$ milhões
- isin: código ISIN (formato BR...)
- isento_ir: se LCI, LCA, CRI ou CRA
- confidence_score: 0.0 a 1.0 baseado na completeza

Regras:
- Seção 2 (Principais Características) tem no máximo 15 páginas
- Lâmina é um documento resumido e padronizado
- NÃO invente informações. Deixe vazio se não encontrar.
- Taxas: mantenha o formato original em taxa_raw. Extraia o número em spread_bps.
- confidence_score: 0.0 a 1.0 (ex: 0.5 para preenchimento mediano)

Preencha os campos da estrutura de saída com os valores extraídos."""


def extrair_prospecto(
    caminho_pdf: str,
    max_paginas: int = 30,
    modelo_llm: str = "llama-3.3-70b-versatile",
    modo_detalhado: bool = False,
) -> ExtracaoResult:
    resultado = ExtracaoResult(caminho_pdf=caminho_pdf)
    texto, total_pag, pag_extraidas = extrair_texto_pdf(caminho_pdf, max_paginas)
    paginas_texto, _ = extrair_paginas_pdf(caminho_pdf, max_paginas)
    resultado.paginas_total = total_pag
    resultado.paginas_extraidas = pag_extraidas
    resultado.tamanho_texto = len(texto)
    resultado.texto_amostra = amostrar_texto(texto, 2000)

    if not texto.strip():
        resultado.extraido.erros.append("Texto vazio")
        return resultado
    if not settings.GROQ_API_KEY:
        resultado.extraido.erros.append("GROQ_API_KEY não configurada")
        return resultado

    prompt_texto = PROMPT_SECAO2
    if modo_detalhado:
        prompt_texto += "\n\nATENÇÃO: Modo detalhado. Re-extraia com cuidado redobrado. Verifique cada campo individualmente."

    try:
        llm = ChatGroq(model=modelo_llm, temperature=0)
        structured_llm = llm.with_structured_output(ProspectoEssencial)
        essencial = structured_llm.invoke([
            SystemMessage(content=prompt_texto),
            HumanMessage(content=f"PROSPECTO:\n{amostrar_texto(texto, 6000)}"),
        ])
        dados = essencial.model_dump()
        completeza = avaliar_completeza(dados)

        resultado.extraido.emissor = essencial.emissor
        resultado.extraido.produto = essencial.produto
        resultado.extraido.indexador = essencial.indexador
        resultado.extraido.taxa_raw = essencial.taxa_raw
        resultado.extraido.spread_bps = _parse_int(essencial.spread_bps)
        resultado.extraido.vencimento = essencial.vencimento
        resultado.extraido.prazo_meses = _parse_int(essencial.prazo_meses)
        resultado.extraido.rating = essencial.rating
        resultado.extraido.garantias = essencial.garantia
        resultado.extraido.coordenador = essencial.coordenador
        resultado.extraido.volume_total = _parse_volume_mm(essencial.volume_mm)
        resultado.extraido.isin = essencial.isin
        resultado.extraido.isento_ir = _parse_bool(essencial.isento_ir)
        resultado.extraido.confidence_score = _parse_float(essencial.confidence_score) or completeza
        resultado.evidencias = _localizar_evidencias(resultado.extraido.model_dump(), paginas_texto)
        resultado.sucesso = campos_preenchidos(dados) >= 2

        conf = resultado.extraido.confidence_score
        logger.info(
            f"[Extrair] {Path(caminho_pdf).name}: {essencial.emissor} | "
            f"{essencial.produto} | conf={conf if conf is not None else 'N/A'}"
        )

    except Exception as e:
        resultado.extraido.erros.append(str(e))
        logger.error(f"[Extrair] Erro: {e}")

    return resultado


def campos_preenchidos(dados: dict) -> int:
    return sum(1 for v in dados.values() if v is not None and v != "" and v is not False)


def _localizar_evidencias(extraido: dict, paginas: List[dict]) -> dict:
    evidencias = {}
    for campo, valor in extraido.items():
        if campo == "erros" or valor in (None, "", [], False):
            continue
        valor_txt = str(valor).strip()
        if not valor_txt:
            continue
        valor_norm = valor_txt.lower()
        for pagina in paginas:
            texto = pagina.get("texto", "")
            texto_norm = texto.lower()
            pos = texto_norm.find(valor_norm)
            if pos < 0 and campo in texto_norm:
                pos = texto_norm.find(campo)
            if pos >= 0:
                inicio = max(pos - 180, 0)
                fim = min(pos + len(valor_txt) + 180, len(texto))
                evidencias[campo] = {
                    "pagina": pagina.get("pagina"),
                    "trecho": " ".join(texto[inicio:fim].split()),
                    "valor": valor_txt,
                }
                break
    return evidencias


def _run_async(coro):
    import asyncio
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    import concurrent.futures
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def extrair_prospecto_batch(
    caminhos_pdf: List[str],
    max_paginas: int = 30,
    max_concurrent: int = 3,
) -> List[ExtracaoResult]:
    import asyncio
    async def _extrair(caminho: str) -> ExtracaoResult:
        return extrair_prospecto(caminho, max_paginas)

    async def _batch():
        sem = asyncio.Semaphore(max_concurrent)
        async def _limitada(caminho: str):
            async with sem:
                return await _extrair(caminho)
        tarefas = [_limitada(c) for c in caminhos_pdf]
        return await asyncio.gather(*tarefas, return_exceptions=True)

    resultados = _run_async(_batch())
    final = []
    for r in resultados:
        if isinstance(r, Exception):
            logger.error(f"[Extrair] Erro batch: {r}")
        else:
            final.append(r)
    return final
