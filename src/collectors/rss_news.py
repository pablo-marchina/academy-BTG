from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
from typing import Any, Dict, List, Optional

import feedparser
import requests

logger = logging.getLogger(__name__)

FONTES_RSS = [
    {"nome": "G1 Economia", "url": "https://g1.globo.com/rss/g1/economia/"},
    {"nome": "InfoMoney", "url": "https://www.infomoney.com.br/feed/"},
    {"nome": "Brazil Journal", "url": "https://braziljournal.com/feed/"},
    {"nome": "Valor Econômico", "url": "https://valor.globo.com/ultimas-noticias/feed.xml"},
]

CACHE: Dict[str, Any] = {}
CACHE_TTL = 3600


def _dedup_noticias(noticias: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    deduped = []
    for n in noticias:
        is_dup = False
        for existing in deduped:
            ratio = SequenceMatcher(None, n.get("titulo", ""), existing.get("titulo", "")).ratio()
            if ratio >= 0.85:
                is_dup = True
                break
        if not is_dup:
            deduped.append(n)
    return deduped


def _match_emissor(titulo: str, resumo: str, emissor: str) -> float:
    score = 0.0
    emissor_lower = emissor.lower()
    palavras = emissor_lower.split()

    for palavra in palavras:
        if palavra in titulo.lower():
            score += 0.6
        elif palavra in resumo.lower():
            score += 0.3

    if emissor_lower in resumo.lower():
        score += 0.1

    return min(score, 1.0)


def _estimar_sentiment(texto: str) -> float:
    positivas = {"alta", "crescimento", "lucro", "recorde", "expansão", "dividendos",
                 "elevação", "upgrade", "positivo", "otimismo", "ganho", "valorização"}
    negativas = {"queda", "prejuízo", "dívida", "risco", "rebaixamento", "downgrade",
                 "negativo", "pessimismo", "perda", "crise", "recuperação judicial", "default"}

    texto_lower = texto.lower()
    palavras = re.findall(r'\w+', texto_lower)

    pos_count = sum(1 for p in palavras if p in positivas)
    neg_count = sum(1 for p in palavras if p in negativas)
    total = pos_count + neg_count

    if total == 0:
        return 0.0
    return round((pos_count - neg_count) / total, 3)


def buscar_noticias(dias: int = 1, limite: int = 50) -> List[Dict[str, Any]]:
    cache_key = f"noticias_{dias}"
    if cache_key in CACHE:
        age = (datetime.now() - CACHE[cache_key]["ts"]).total_seconds()
        if age < CACHE_TTL:
            return CACHE[cache_key]["data"]

    todas: List[Dict[str, Any]] = []
    data_limite = datetime.now(timezone.utc) - timedelta(days=dias)

    for fonte in FONTES_RSS:
        try:
            feed = feedparser.parse(fonte["url"])
            for entry in feed.entries[:20]:
                published = entry.get("published_parsed")
                if published:
                    from time import mktime
                    dt = datetime.fromtimestamp(mktime(published), tz=timezone.utc)
                    if dt < data_limite:
                        continue
                todas.append({
                    "fonte": fonte["nome"],
                    "titulo": entry.get("title", ""),
                    "resumo": entry.get("summary", "")[:500],
                    "url": entry.get("link", ""),
                    "data": dt.isoformat() if published else None,
                    "sentiment": 0,
                })
        except Exception as e:
            logger.warning(f"Erro ao acessar RSS {fonte['nome']}: {e}")

    todas = _dedup_noticias(todas)

    for n in todas:
        n["sentiment"] = _estimar_sentiment(f"{n['titulo']} {n['resumo']}")

    resultado = sorted(todas, key=lambda x: x.get("data", ""), reverse=True)[:limite]
    CACHE[cache_key] = {"data": resultado, "ts": datetime.now()}
    return resultado


def buscar_noticias_emissor(emissor: str, dias: int = 30) -> List[Dict[str, Any]]:
    todas = buscar_noticias(dias=dias, limite=200)
    noticias_emissor = []

    for n in todas:
        score = _match_emissor(n.get("titulo", ""), n.get("resumo", ""), emissor)
        if score >= 0.3:
            n["match_score"] = score
            noticias_emissor.append(n)

    return sorted(noticias_emissor, key=lambda x: x.get("match_score", 0), reverse=True)[:20]
