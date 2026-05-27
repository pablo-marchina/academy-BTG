from __future__ import annotations

import logging
import re
import unicodedata
from pathlib import Path
from typing import List, Optional

from langchain_core.messages import HumanMessage, SystemMessage
from langchain_groq import ChatGroq

from ..config import settings
from ..models.extracted import ExtracaoResult
from .documentos_pdf import paginas_relevantes, texto_das_paginas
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


def _parse_numero_br(valor: str) -> Optional[float]:
    if not valor:
        return None
    s = valor.strip().replace(" ", "")
    if "," in s and "." in s:
        s = s.replace(".", "").replace(",", ".")
    elif "," in s:
        s = s.replace(",", ".")
    elif s.count(".") > 1:
        s = s.replace(".", "")
    try:
        return float(s)
    except ValueError:
        return None


def _sem_acentos(valor: str | None) -> str:
    texto = str(valor or "").lower()
    texto = unicodedata.normalize("NFKD", texto)
    return "".join(ch for ch in texto if not unicodedata.combining(ch))


def _parse_preco(valor: str | None) -> Optional[float]:
    if not valor:
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    match = re.search(r"R\$\s*([\d.,]+)|\b([\d]{1,3}(?:[.,]\d{2,6})?)\b", valor)
    if not match:
        return None
    return _parse_numero_br(match.group(1) or match.group(2) or "")


def _parse_monetario_reais(valor: str | None) -> Optional[float]:
    if not valor:
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    texto = _sem_acentos(valor)
    match = re.search(r"([\d.]+(?:,\d+)?)\s*(bilhoes|milhoes|mil|bi|mi)?", texto)
    if not match:
        return None
    numero = _parse_numero_br(match.group(1))
    if numero is None:
        return None
    unidade = match.group(2) or ""
    if "bilh" in unidade or unidade == "bi":
        return numero * 1_000_000_000
    if "milh" in unidade or unidade == "mi":
        return numero * 1_000_000
    if unidade == "mil":
        return numero * 1_000
    return numero


def _parse_quantidade(valor: str | None) -> Optional[float]:
    if not valor:
        return None
    if isinstance(valor, (int, float)):
        return float(valor)
    match = re.search(r"([\d.]+(?:,\d+)?)", valor)
    return _parse_numero_br(match.group(1)) if match else None


def _parse_data_br(valor: str | None) -> Optional[str]:
    if not valor:
        return None
    match = re.search(r"(\d{1,2})/(\d{1,2})/(\d{4})", valor)
    if match:
        dia, mes, ano = match.groups()
        return f"{ano}-{int(mes):02d}-{int(dia):02d}"
    match = re.search(r"(\d{4})-(\d{2})-(\d{2})", valor)
    return match.group(0) if match else None


def _primeiro_match(texto: str, padroes: list[str], flags: int = re.IGNORECASE) -> Optional[str]:
    for padrao in padroes:
        m = re.search(padrao, texto, flags)
        if m:
            return " ".join((m.group(1) if m.groups() else m.group(0)).split())
    return None


def _primeiro_match_completo(texto: str, padroes: list[str], flags: int = re.IGNORECASE) -> Optional[str]:
    for padrao in padroes:
        m = re.search(padrao, texto, flags)
        if m:
            return " ".join(m.group(0).split())
    return None


def _extrair_heuristico(texto: str, nome_arquivo: str = "") -> ProspectoEssencial:
    base = f"{nome_arquivo}\n{texto[:25000]}"
    produto = _primeiro_match(
        base,
        [
            r"\b(Deb[eê]ntures?)\b",
            r"\b(Certificados? de Receb[ií]veis Imobili[aá]rios|CRI)\b",
            r"\b(Certificados? de Receb[ií]veis do Agroneg[oó]cio|CRA)\b",
            r"\b(Fundo de Investimento Imobili[aá]rio|FII)\b",
            r"\b(FIDC|FIP|FIAGRO|Notas? Comerciais?)\b",
        ],
    ) or ""
    indexador = _primeiro_match(base, [r"\b(IPCA|CDI|DI|Taxa DI|SELIC|IGP-?M|PR[EÉ])\b"]) or ""
    taxa_raw = _primeiro_match(
        base,
        [
            r"((?:IPCA|CDI|DI|Taxa DI|SELIC|IGP-?M)\s*(?:\+|mais)?\s*\d{1,3}(?:[,.]\d{1,4})?\s*%?\s*(?:a\.a\.|ao ano)?)",
            r"(\d{1,3}(?:[,.]\d{1,4})?\s*%\s*(?:do\s*)?(?:CDI|DI|Taxa DI|IPCA|SELIC))",
        ],
    ) or ""
    spread_bps = None
    spread_match = re.search(r"\+\s*(\d{1,2}(?:[,.]\d{1,4})?)\s*%", taxa_raw)
    if spread_match:
        numero = _parse_numero_br(spread_match.group(1))
        spread_bps = int(round(numero * 100)) if numero is not None else None

    rating = _primeiro_match(base, [r"\b((?:br)?AAA|(?:br)?AA[+-]?|(?:br)?A[+-]?|(?:br)?BBB[+-]?)\b"])
    rating_agencia = _primeiro_match(base, [r"\b(Fitch|Moody'?s|S&P|Standard\s*&\s*Poor'?s|Austin|Liberum)\b"])
    isin = _primeiro_match(base, [r"\b(BR[A-Z0-9]{10})\b"])
    ticker = _ticker_observado(base)
    coordenador = _primeiro_match(
        base,
        [
            r"Coordenador(?:\s+L[ií]der)?[:\s]+([A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-Za-zÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç&.\s()/-]{3,90})",
            r"Institui[cç][aã]o Intermedi[aá]ria L[ií]der[:\s]+([A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-Za-zÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç&.\s()/-]{3,90})",
        ],
    )
    administrador = _primeiro_match(base, [r"Administrador(?:a)?[:\s]+([A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-Za-zÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç&.\s()/-]{3,90})"])
    gestor = _primeiro_match(base, [r"Gestor(?:a)?[:\s]+([A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-Za-zÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç&.\s()/-]{3,90})"])
    custodiante = _primeiro_match(base, [r"Custodiante[:\s]+([A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-Za-zÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç&.\s()/-]{3,90})"])
    escriturador = _primeiro_match(base, [r"Escriturador(?:a)?[:\s]+([A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-Za-zÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç&.\s()/-]{3,90})"])
    publico_alvo = _primeiro_match(base, [r"P[uú]blico[-\s]alvo[:\s]+(.{10,180})"])
    cronograma = _primeiro_match(base, [r"Cronograma[:\s]+(.{10,240})"])
    inicio_reserva = _parse_data_br(_primeiro_match(base, [r"(?:inicio|in[iÃ­]cio).{0,30}(?:periodo de reserva|per[iÃ­]odo de reserva|reserva)[:\s-]*(\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})"]))
    fim_reserva = _parse_data_br(_primeiro_match(base, [r"(?:fim|encerramento).{0,30}(?:periodo de reserva|per[iÃ­]odo de reserva|reserva)[:\s-]*(\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})"]))
    liquidacao = _parse_data_br(_primeiro_match(base, [r"(?:liquida[cÃ§][aÃ£]o)[:\s-]*(\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d{2}-\d{2})"]))
    garantia = _primeiro_match(base, [r"(?:garantia|garantias)[:\s]+(.{5,180})"])
    lastro = _primeiro_match(base, [r"(?:lastro|ativos[-\s]lastro|cr[eÃ©]ditos[-\s]lastro)[:\s]+(.{5,220})"])
    destinacao_recursos = _primeiro_match(base, [r"(?:destina[cÃ§][aÃ£]o dos recursos)[:\s]+(.{10,260})"])
    subordinacao = _primeiro_match(base, [r"(?:subordina[cÃ§][aÃ£]o|classe subordinada|cotas subordinadas)[:\s]+(.{5,180})"])
    preco_oferta_raw = _primeiro_match(
        base,
        [
            r"(?:pre[cç]o\s+por\s+cota|pre[cç]o\s+de\s+emiss[aã]o|valor\s+unit[aá]rio)[:\s]+(R\$\s*[\d.,]+)",
            r"(?:pre[cç]o\s+por\s+cota|pre[cç]o\s+de\s+emiss[aã]o|valor\s+unit[aá]rio)[:\s]+([\d.,]+)",
        ],
    )
    vencimento = _primeiro_match(
        base,
        [
            r"(?:vencimento|data de vencimento)[:\s]+(\d{1,2}/\d{1,2}/\d{4})",
            r"(?:vencimento|data de vencimento)[:\s]+(\d{4}-\d{2}-\d{2})",
        ],
    )
    volume_raw = _primeiro_match_completo(
        base,
        [
            r"(?:valor total|volume total|montante total)[:\s]*(?:de\s*)?R\$\s*([\d.,]+)\s*(milh[oõ]es|bilh[oõ]es)?",
            r"R\$\s*([\d.,]+)\s*(milh[oõ]es|bilh[oõ]es)",
        ],
    )

    valor_nominal_raw = _primeiro_match(base, [r"(?:valor nominal unit[aÃ¡]rio|valor unit[aÃ¡]rio|valor nominal)[:\s]*(?:R\$\s*)?([\d.,]+)"])
    quantidade_raw = _primeiro_match(base, [r"(?:quantidade total|quantidade de cotas|n[uÃº]mero de cotas|quantidade ofertada)[:\s]*([\d.,]+)"])
    patrimonio_raw = _primeiro_match(base, [r"(?:patrim[oÃ´]nio l[iÃ­]quido)[:\s]*(?:R\$\s*)?([\d.,]+\s*(?:milh[oÃµ]es|bilh[oÃµ]es|mi|bi)?)"])
    vpc_raw = _primeiro_match(base, [r"(?:valor patrimonial por cota|valor patrimonial da cota)[:\s]*(?:R\$\s*)?([\d.,]+)"])

    volume_mm = ""
    if volume_raw:
        valor_total = _parse_monetario_reais(volume_raw)
        if valor_total is not None:
            volume_mm = str(round(valor_total / 1_000_000, 2))
    if coordenador and coordenador.strip().lower() in {"lider", "líder", "realizou o procedimento de bookbuilding"}:
        coordenador = None

    preenchidos = sum(bool(v) for v in [produto, indexador, taxa_raw, rating, isin, coordenador, vencimento, volume_mm])
    return ProspectoEssencial(
        produto=produto.lower(),
        indexador=indexador.replace("Taxa DI", "CDI").replace("DI", "CDI"),
        taxa_raw=taxa_raw,
        spread_bps=str(spread_bps) if spread_bps is not None else None,
        vencimento=vencimento,
        rating=rating,
        rating_agencia=rating_agencia,
        garantia=garantia,
        lastro=lastro,
        coordenador=coordenador,
        ticker=ticker,
        volume_mm=volume_mm,
        isin=isin,
        publico_alvo=publico_alvo,
        cronograma=cronograma,
        inicio_reserva=inicio_reserva,
        fim_reserva=fim_reserva,
        liquidacao=liquidacao,
        preco_oferta=str(_parse_preco(preco_oferta_raw)) if _parse_preco(preco_oferta_raw) is not None else None,
        valor_total=str(_parse_monetario_reais(volume_raw)) if _parse_monetario_reais(volume_raw) is not None else None,
        valor_nominal=str(_parse_preco(valor_nominal_raw)) if _parse_preco(valor_nominal_raw) is not None else None,
        quantidade_total=str(_parse_quantidade(quantidade_raw)) if _parse_quantidade(quantidade_raw) is not None else None,
        patrimonio_liquido=str(_parse_monetario_reais(patrimonio_raw)) if _parse_monetario_reais(patrimonio_raw) is not None else None,
        numero_cotas=str(_parse_quantidade(quantidade_raw)) if _parse_quantidade(quantidade_raw) is not None else None,
        valor_patrimonial_por_cota=str(_parse_preco(vpc_raw)) if _parse_preco(vpc_raw) is not None else None,
        administrador=administrador,
        gestor=gestor,
        custodiante=custodiante,
        escriturador=escriturador,
        destinacao_recursos=destinacao_recursos,
        subordinacao=subordinacao,
        isento_ir="true" if produto and produto.lower() in {"cri", "cra"} else None,
        confidence_score=str(round(min(0.95, preenchidos / 8), 2)),
    )


def _preencher_vazios(destino, origem: ProspectoEssencial) -> None:
    for campo, valor in origem.model_dump().items():
        if valor not in (None, "", False) and not getattr(destino, campo, None):
            setattr(destino, campo, valor)


def _indexador_valido(valor: str | None) -> str:
    texto = (valor or "").strip().upper()
    mapa = {
        "DI": "CDI",
        "TAXA DI": "CDI",
        "CDI": "CDI",
        "IPCA": "IPCA",
        "SELIC": "SELIC",
        "IGP-M": "IGP-M",
        "IGPM": "IGP-M",
        "PRE": "PRE",
        "PRÉ": "PRE",
    }
    return mapa.get(texto, "")


def _rating_valido(valor: str | None) -> str | None:
    texto = (valor or "").strip()
    if not texto:
        return None
    if not re.fullmatch(r"(?:br)?(?:AAA|AA[+-]?|A[+-]?|BBB[+-]?)", texto, flags=re.IGNORECASE):
        return None
    if texto.upper() == "A":
        return None
    return texto


def _coordenador_valido(valor: str | None) -> str | None:
    texto = " ".join(str(valor or "").split())
    if len(texto) < 4 or len(texto) > 140:
        return None
    bloqueios = {"lider", "líder", "da oferta", "realizou o procedimento de bookbuilding"}
    if texto.lower() in bloqueios:
        return None
    return texto


def _ticker_observado(texto: str | None) -> str | None:
    base = " ".join(str(texto or "").split())
    if not base:
        return None
    padroes = [
        r"c[oó]digo\s+de\s+negocia[cç][aã]o(?:\s+na\s+B3)?\s*[:\-]?\s*([A-Z]{4}11)\b",
        r"ticker\s*[:\-]?\s*([A-Z]{4}11)\b",
        r"negociad[ao]s?\s+sob\s+o\s+c[oó]digo\s*[:\-]?\s*([A-Z]{4}11)\b",
        r"sob\s+o\s+c[oó]digo\s+de\s+negocia[cç][aã]o\s*[:\-]?\s*([A-Z]{4}11)\b",
    ]
    encontrados: set[str] = set()
    for padrao in padroes:
        encontrados.update(m.group(1).upper() for m in re.finditer(padrao, base, re.IGNORECASE))
    return next(iter(encontrados)) if len(encontrados) == 1 else None


def _ticker_valido(valor: str | None) -> str | None:
    texto = " ".join(str(valor or "").split()).upper()
    return texto if re.fullmatch(r"[A-Z]{4}11", texto) else None


logger = logging.getLogger(__name__)
_LLM_EXTRACTION_DISABLED = False

PROMPT_SECAO2 = """Você é um especialista em prospectos de ofertas primárias de renda fixa brasileiras.
Foque na seção "Principais Características da Oferta" (máximo 15 páginas) ou na "Lâmina da Oferta".

Extraia APENAS estes campos quando estiverem literalmente no documento:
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
- ticker: código de negociação na B3 apenas se aparecer explicitamente no documento (ex: VRTM11)
- volume_mm: volume em R$ milhões
- isin: código ISIN (formato BR...)
- publico_alvo: público-alvo declarado
- cronograma: datas principais do cronograma em texto
- preco_oferta: preço de emissão/cota/valor unitário
- administrador, gestor, custodiante, escriturador: instituições indicadas
- isento_ir: se LCI, LCA, CRI ou CRA
- confidence_score: 0.0 a 1.0 baseado na completeza

Regras:
- Seção 2 (Principais Características) tem no máximo 15 páginas
- Lâmina é um documento resumido e padronizado
- NÃO invente informações. Deixe vazio se não encontrar.
- Taxas: mantenha o formato original em taxa_raw. Extraia o número em spread_bps.
- confidence_score: 0.0 a 1.0 (ex: 0.5 para preenchimento mediano)

Preencha os campos da estrutura de saída com os valores extraídos."""


def _extrair_prospecto_legacy(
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
        resultado.extraido.ticker = _ticker_valido(essencial.ticker)
        resultado.extraido.volume_total = _parse_volume_mm(essencial.volume_mm)
        resultado.extraido.isin = essencial.isin
        resultado.extraido.publico_alvo = essencial.publico_alvo or resultado.extraido.publico_alvo
        resultado.extraido.cronograma = essencial.cronograma or resultado.extraido.cronograma
        resultado.extraido.preco_oferta = _parse_preco(essencial.preco_oferta) or resultado.extraido.preco_oferta
        resultado.extraido.administrador = essencial.administrador or resultado.extraido.administrador
        resultado.extraido.gestor = essencial.gestor or resultado.extraido.gestor
        resultado.extraido.custodiante = essencial.custodiante or resultado.extraido.custodiante
        resultado.extraido.escriturador = essencial.escriturador or resultado.extraido.escriturador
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


def _aplicar_essencial(
    resultado: ExtracaoResult,
    essencial: ProspectoEssencial,
    paginas_texto: List[dict],
    completeza: Optional[float] = None,
) -> None:
    dados = essencial.model_dump()
    resultado.extraido.emissor = essencial.emissor or resultado.extraido.emissor
    resultado.extraido.produto = essencial.produto or resultado.extraido.produto
    resultado.extraido.indexador = _indexador_valido(essencial.indexador) or resultado.extraido.indexador
    resultado.extraido.taxa_raw = essencial.taxa_raw or resultado.extraido.taxa_raw
    resultado.extraido.spread_bps = _parse_int(essencial.spread_bps) or resultado.extraido.spread_bps
    resultado.extraido.vencimento = essencial.vencimento or resultado.extraido.vencimento
    resultado.extraido.prazo_meses = _parse_int(essencial.prazo_meses) or resultado.extraido.prazo_meses
    resultado.extraido.rating = _rating_valido(essencial.rating) or resultado.extraido.rating
    resultado.extraido.rating_agencia = essencial.rating_agencia or resultado.extraido.rating_agencia
    resultado.extraido.garantias = essencial.garantia or resultado.extraido.garantias
    resultado.extraido.lastro = essencial.lastro or resultado.extraido.lastro
    resultado.extraido.coordenador = _coordenador_valido(essencial.coordenador) or resultado.extraido.coordenador
    resultado.extraido.ticker = _ticker_valido(essencial.ticker) or resultado.extraido.ticker
    resultado.extraido.volume_total = _parse_volume_mm(essencial.volume_mm) or resultado.extraido.volume_total
    resultado.extraido.isin = essencial.isin or resultado.extraido.isin
    resultado.extraido.publico_alvo = essencial.publico_alvo or resultado.extraido.publico_alvo
    resultado.extraido.cronograma = essencial.cronograma or resultado.extraido.cronograma
    resultado.extraido.inicio_reserva = essencial.inicio_reserva or resultado.extraido.inicio_reserva
    resultado.extraido.fim_reserva = essencial.fim_reserva or resultado.extraido.fim_reserva
    resultado.extraido.liquidacao = essencial.liquidacao or resultado.extraido.liquidacao
    resultado.extraido.preco_oferta = _parse_preco(essencial.preco_oferta) or resultado.extraido.preco_oferta
    resultado.extraido.valor_total = _parse_monetario_reais(essencial.valor_total) or resultado.extraido.valor_total
    resultado.extraido.valor_nominal = _parse_preco(essencial.valor_nominal) or resultado.extraido.valor_nominal
    resultado.extraido.quantidade_total = _parse_quantidade(essencial.quantidade_total) or resultado.extraido.quantidade_total
    resultado.extraido.patrimonio_liquido = _parse_monetario_reais(essencial.patrimonio_liquido) or resultado.extraido.patrimonio_liquido
    resultado.extraido.numero_cotas = _parse_quantidade(essencial.numero_cotas) or resultado.extraido.numero_cotas
    resultado.extraido.valor_patrimonial_por_cota = (
        _parse_preco(essencial.valor_patrimonial_por_cota) or resultado.extraido.valor_patrimonial_por_cota
    )
    resultado.extraido.administrador = essencial.administrador or resultado.extraido.administrador
    resultado.extraido.gestor = essencial.gestor or resultado.extraido.gestor
    resultado.extraido.custodiante = essencial.custodiante or resultado.extraido.custodiante
    resultado.extraido.escriturador = essencial.escriturador or resultado.extraido.escriturador
    resultado.extraido.destinacao_recursos = essencial.destinacao_recursos or resultado.extraido.destinacao_recursos
    resultado.extraido.subordinacao = essencial.subordinacao or resultado.extraido.subordinacao
    parsed_ir = _parse_bool(essencial.isento_ir)
    resultado.extraido.isento_ir = parsed_ir if parsed_ir is not None else resultado.extraido.isento_ir
    resultado.extraido.confidence_score = _parse_float(essencial.confidence_score) or completeza or avaliar_completeza(dados)
    resultado.evidencias = _localizar_evidencias(resultado.extraido.model_dump(), paginas_texto)
    resultado.sucesso = campos_preenchidos(dados) >= 2


def extrair_prospecto(
    caminho_pdf: str,
    max_paginas: int = 30,
    modelo_llm: str = "llama-3.3-70b-versatile",
    modo_detalhado: bool = False,
    tipo_documento: str = "outro",
    lacunas: set[str] | None = None,
) -> ExtracaoResult:
    global _LLM_EXTRACTION_DISABLED
    resultado = ExtracaoResult(caminho_pdf=caminho_pdf)
    scan_limit = settings.PDF_PAGE_SCAN_LIMIT if settings.PDF_PAGE_SCAN_LIMIT is not None else max_paginas
    paginas_indexadas, total_pag = extrair_paginas_pdf(caminho_pdf, scan_limit)
    paginas_texto = paginas_relevantes(
        paginas_indexadas,
        tipo_documento=tipo_documento,
        lacunas=lacunas,
        limite=settings.PDF_SELECTED_PAGE_LIMIT,
    )
    if not paginas_texto:
        paginas_texto = paginas_indexadas[: settings.PDF_SELECTED_PAGE_LIMIT]
    texto = texto_das_paginas(paginas_texto, settings.PDF_SELECTED_TEXT_MAX_CHARS)
    if not texto and not paginas_indexadas:
        texto, total_pag, pag_extraidas = extrair_texto_pdf(caminho_pdf, max_paginas)
        paginas_texto, _ = extrair_paginas_pdf(caminho_pdf, max_paginas)
    else:
        pag_extraidas = len(paginas_texto)
    resultado.paginas_total = total_pag
    resultado.paginas_extraidas = pag_extraidas
    resultado.documento_tipo = tipo_documento
    resultado.paginas_relevantes = [
        int(p.get("pagina") or 0) for p in paginas_texto if p.get("pagina")
    ]
    resultado.tamanho_texto = len(texto)
    resultado.texto_amostra = amostrar_texto(texto, 2000)

    if not texto.strip():
        resultado.extraido.erros.append("Texto vazio")
        return resultado

    heuristico = _extrair_heuristico(texto, Path(caminho_pdf).name)
    if not settings.GROQ_API_KEY or _LLM_EXTRACTION_DISABLED:
        _aplicar_essencial(resultado, heuristico, paginas_texto)
        if not settings.GROQ_API_KEY:
            resultado.extraido.erros.append("GROQ_API_KEY nao configurada; usada extracao heuristica")
        return resultado

    prompt_texto = PROMPT_SECAO2
    if modo_detalhado:
        prompt_texto += "\n\nATENCAO: Modo detalhado. Re-extraia com cuidado redobrado. Verifique cada campo individualmente."

    try:
        llm = ChatGroq(model=modelo_llm, temperature=0)
        structured_llm = llm.with_structured_output(ProspectoEssencial)
        essencial = structured_llm.invoke([
            SystemMessage(content=prompt_texto),
            HumanMessage(content=f"PROSPECTO:\n{amostrar_texto(texto, 6000)}"),
        ])
        _preencher_vazios(essencial, heuristico)
        dados = essencial.model_dump()
        completeza = avaliar_completeza(dados)
        _aplicar_essencial(resultado, essencial, paginas_texto, completeza)

        conf = resultado.extraido.confidence_score
        logger.info(
            f"[Extrair] {Path(caminho_pdf).name}: {resultado.extraido.emissor} | "
            f"{resultado.extraido.produto} | conf={conf if conf is not None else 'N/A'}"
        )

    except Exception as e:
        if "rate_limit" in str(e).lower() or "429" in str(e):
            _LLM_EXTRACTION_DISABLED = True
        _aplicar_essencial(resultado, heuristico, paginas_texto)
        resultado.extraido.erros.append(str(e))
        logger.error(f"[Extrair] Erro LLM; heuristica aplicada: {e}")

    return resultado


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
