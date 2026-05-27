from __future__ import annotations

import logging
from collections import Counter
from typing import Any, Dict, List

from ..db.engine import SessionLocal
from ..db.models import Oferta
from .produto_map import normalizar_produto

logger = logging.getLogger(__name__)

DISTRIBUIDORES = ["btg", "xp", "genial", "anbima", "cvm"]


def coverage_map() -> Dict[str, Any]:
    """Matriz distribuidor x produto: quantas ofertas cada um cobre."""
    session = SessionLocal()
    try:
        ofertas = session.query(Oferta).all()
        coverage: Dict[str, Counter] = {}
        for o in ofertas:
            fonte = (o.fonte or "outro").split("_")[0]
            if fonte not in coverage:
                coverage[fonte] = Counter()
            coverage[fonte][normalizar_produto(o.produto or "outro")] += 1

        produtos = sorted(set(p for c in coverage.values() for p in c))
        matriz = []
        for fonte in DISTRIBUIDORES + sorted(set(coverage.keys()) - set(DISTRIBUIDORES)):
            row = {"fonte": fonte}
            for p in produtos:
                row[p] = coverage.get(fonte, {}).get(p, 0)
            matriz.append(row)

        return {
            "distribuidores": DISTRIBUIDORES,
            "produtos": produtos,
            "matriz": matriz,
        }
    finally:
        session.close()


def gap_analysis() -> List[Dict[str, Any]]:
    """Ofertas presentes no mercado (CVM/ANBIMA) mas não em cada plataforma."""
    session = SessionLocal()
    try:
        ofertas = session.query(Oferta).all()
        fontes_por_codigo: Dict[str, set] = {}
        dados_por_codigo: Dict[str, Dict] = {}
        for o in ofertas:
            cod = o.codigo or o.emissor or ""
            if not cod or not (o.codigo or o.emissor):
                continue
            if not (o.emissor or o.taxa_raw or o.volume_mm or o.vencimento):
                continue
            fonte = (o.fonte or "outro").split("_")[0]
            if cod not in fontes_por_codigo:
                fontes_por_codigo[cod] = set()
                dados_por_codigo[cod] = {"emissor": o.emissor, "produto": o.produto, "codigo": cod}
            fontes_por_codigo[cod].add(fonte)

        gaps = []
        for cod, fontes in fontes_por_codigo.items():
            ausentes = [d for d in DISTRIBUIDORES if d not in fontes and d != "cvm"]
            if ausentes and "anbima" in fontes:
                gaps.append({**dados_por_codigo[cod], "presente_em": list(fontes), "ausente_em": ausentes})

        gaps.sort(key=lambda x: len(x["ausente_em"]), reverse=True)
        return gaps[:50]
    finally:
        session.close()


def market_share() -> Dict[str, Any]:
    """Participação de cada distribuidor no total de ofertas."""
    session = SessionLocal()
    try:
        ofertas = session.query(Oferta).all()
        fontes = Counter()
        for o in ofertas:
            fonte = (o.fonte or "outro").split("_")[0]
            fontes[fonte] += 1
        total = sum(fontes.values()) or 1
        return {
            "total_ofertas": total,
            "share": {f: round(c / total * 100, 1) for f, c in fontes.most_common()},
        }
    finally:
        session.close()


def ofertas_sem_btg() -> List[Dict[str, Any]]:
    session = SessionLocal()
    try:
        ofertas = session.query(Oferta).filter(
            Oferta.coordenador.isnot(None),
            Oferta.coordenador != "",
        ).all()
        resultado = []
        for o in ofertas:
            coord = (o.coordenador or "").lower()
            if "btg" not in coord:
                resultado.append({
                    "codigo": o.codigo,
                    "emissor": o.emissor,
                    "produto": o.produto,
                    "coordenador": o.coordenador,
                    "taxa_raw": o.taxa_raw,
                    "volume_mm": o.volume_mm,
                    "score": o.score_atratividade,
                    "spread_bps": o.spread_curva_bps,
                })
        resultado.sort(key=lambda x: x.get("score", 0) or 0, reverse=True)
        return resultado[:50]
    finally:
        session.close()


def gap_btg_vs_mercado() -> List[Dict[str, Any]]:
    session = SessionLocal()
    try:
        ofertas = session.query(Oferta).filter(
            Oferta.spread_curva_bps.isnot(None),
            Oferta.indexador.isnot(None),
        ).all()
        mercados: Dict[str, list] = {}
        btg: Dict[str, list] = {}
        for o in ofertas:
            idx = (o.indexador or "").upper().strip()
            if not idx:
                continue
            coord = (o.coordenador or "").lower()
            if "btg" in coord:
                btg.setdefault(idx, []).append(o.spread_curva_bps)
            mercados.setdefault(idx, []).append(o.spread_curva_bps)

        gaps = []
        for idx in sorted(set(list(btg.keys()) + list(mercados.keys()))):
            spreads_btg = btg.get(idx, [])
            spreads_mercado = mercados.get(idx, [])
            if spreads_btg and spreads_mercado:
                media_btg = sum(spreads_btg) / len(spreads_btg)
                media_mercado = sum(spreads_mercado) / len(spreads_mercado)
                gaps.append({
                    "indexador": idx,
                    "media_btg_bps": round(media_btg, 1),
                    "media_mercado_bps": round(media_mercado, 1),
                    "diferenca_bps": round(media_btg - media_mercado, 1),
                    "n_ofertas_btg": len(spreads_btg),
                    "n_ofertas_mercado": len(spreads_mercado),
                })
        return gaps
    finally:
        session.close()


def taxa_media_mercado(indexador: str) -> Dict[str, Any]:
    session = SessionLocal()
    try:
        ofertas = session.query(Oferta).filter(
            Oferta.indexador.ilike(f"%{indexador}%"),
            Oferta.spread_curva_bps.isnot(None),
        ).all()
        spreads = [o.spread_curva_bps for o in ofertas if o.spread_curva_bps]
        if not spreads:
            return {"indexador": indexador, "spread_medio": None, "n_ofertas": 0}
        return {
            "indexador": indexador,
            "spread_medio": round(sum(spreads) / len(spreads), 1),
            "spread_min": round(min(spreads), 1),
            "spread_max": round(max(spreads), 1),
            "n_ofertas": len(spreads),
        }
    finally:
        session.close()


def historico_taxa_emissor(cnpj: str) -> List[Dict[str, Any]]:
    session = SessionLocal()
    try:
        ofertas = session.query(Oferta).filter(
            (Oferta.cnpj_emissor == cnpj) | (Oferta.cnpj == cnpj),
            Oferta.spread_curva_bps.isnot(None),
        ).order_by(Oferta.data_registro).all()
        return [
            {
                "codigo": o.codigo,
                "produto": o.produto,
                "indexador": o.indexador,
                "taxa_raw": o.taxa_raw,
                "spread_bps": o.spread_curva_bps,
                "volume_mm": o.volume_mm,
                "data_registro": o.data_registro,
            }
            for o in ofertas
        ]
    finally:
        session.close()


def pricing_heatmap() -> List[Dict[str, Any]]:
    """Spreads médios por distribuidor e produto."""
    session = SessionLocal()
    try:
        ofertas = session.query(Oferta).filter(Oferta.spread_curva_bps.isnot(None)).all()
        dados: Dict[str, Dict[str, list]] = {}
        for o in ofertas:
            fonte = (o.fonte or "outro").split("_")[0]
            produto = normalizar_produto(o.produto or "outro")
            if fonte not in dados:
                dados[fonte] = {}
            if produto not in dados[fonte]:
                dados[fonte][produto] = []
            dados[fonte][produto].append(o.spread_curva_bps)

        resultado = []
        for fonte, produtos in dados.items():
            for produto, spreads in produtos.items():
                resultado.append({
                    "fonte": fonte,
                    "produto": produto,
                    "spread_medio": round(sum(spreads) / len(spreads), 1) if spreads else None,
                    "n_ofertas": len(spreads),
                })
        return resultado
    finally:
        session.close()
