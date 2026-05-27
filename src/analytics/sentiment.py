from __future__ import annotations

import logging
import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, Literal, Optional

logger = logging.getLogger(__name__)

CACHE: dict[str, tuple[dict, datetime]] = {}
CACHE_TTL_MIN = 360  # 6h

def _get_cached(emissor: str) -> Optional[dict]:
    item = CACHE.get(emissor.upper().strip())
    if item and datetime.now() - item[1] < timedelta(minutes=CACHE_TTL_MIN):
        return item[0]
    return None

def _set_cache(emissor: str, dados: dict) -> None:
    CACHE[emissor.upper().strip()] = (dados, datetime.now())

def _classificar_via_groq(texto: str, emissor: str) -> float:
    """Classifica sentimento de uma noticia via Groq LLM."""
    from groq import Groq
    client = Groq(api_key=os.environ.get("GROQ_API_KEY", ""))
    prompt = (
        f"Classifique o sentimento desta noticia sobre {emissor} "
        f"como positiva (+1), neutra (0) ou negativa (-1). "
        f"Responda APENAS com o numero.\n\nNoticia: {texto[:2000]}"
    )
    try:
        resp = client.chat.completions.create(
            model="llama-3.1-8b-instant",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
            max_tokens=5,
        )
        raw = resp.choices[0].message.content.strip()
        return max(-1.0, min(1.0, float(raw)))
    except (ValueError, TypeError, Exception) as e:
        logger.warning("Falha ao classificar sentimento: %s", e)
        return 0.0

def classificar_noticia(texto: str) -> float:
    return _classificar_via_groq(texto, "")

def _buscar_noticias_rss(emissor: str, dias: int = 30) -> list[dict]:
    """Busca noticias do emissor no RSS news."""
    try:
        from ..collectors.rss_news import buscar_noticias_emissor
        return buscar_noticias_emissor(emissor, dias)
    except ImportError:
        logger.debug("rss_news nao disponivel")
        return []

def _buscar_fatos_relevantes(emissor: str, dias: int = 30) -> list[dict]:
    """Busca fatos relevantes do emissor na CVM IPE."""
    try:
        from ..collectors.cvm_ipe import buscar_fatos_relevantes
        return buscar_fatos_relevantes(emissor, dias)
    except ImportError:
        logger.debug("cvm_ipe nao disponivel")
        return []

def analisar_sentimento(emissor: str, dias: int = 30) -> Optional[dict]:
    if not emissor:
        return None

    cached = _get_cached(emissor)
    if cached:
        return cached

    noticias = _buscar_noticias_rss(emissor, dias)
    fatos = _buscar_fatos_relevantes(emissor, dias)

    if not noticias and not fatos:
        return None

    textos = []
    for n in noticias:
        titulo = n.get("titulo", "")
        resumo = n.get("resumo", "")
        textos.append(f"{titulo}. {resumo}")
    for f in fatos:
        textos.append(f.get("assunto", f.get("descricao", f.get("texto", ""))))

    if not textos:
        return None

    # Batch classification (max 5 to avoid TPM limits)
    scores = []
    for t in textos[:5]:
        s = _classificar_via_groq(t, emissor)
        scores.append(s)

    score_medio = sum(scores) / len(scores) if scores else 0.0
    classificacao: Literal["positivo", "neutro", "negativo"] = (
        "positivo" if score_medio > 0.2 else
        "negativo" if score_medio < -0.2 else
        "neutro"
    )
    confianca: Literal["alta", "media", "baixa"] = (
        "alta" if len(textos) >= 5 else
        "media" if len(textos) >= 2 else
        "baixa"
    )

    result = {
        "emissor": emissor,
        "score_agregado": round(score_medio, 4),
        "classificacao": classificacao,
        "confianca": confianca,
        "qtd_noticias": len(noticias),
        "qtd_fatos_relevantes": len(fatos),
        "periodo_dias": dias,
        "data_analise": datetime.now().isoformat(),
    }
    _set_cache(emissor, result)
    return result
