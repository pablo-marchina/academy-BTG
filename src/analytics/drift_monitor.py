from __future__ import annotations

import logging
from typing import Any, Dict, List, Optional

import numpy as np

from ..analytics.score_ml import prever_score
from ..analytics.score_xgb import prever_xgboost
from ..db.engine import SessionLocal
from ..db.models import Oferta

logger = logging.getLogger(__name__)

_FEATURES_BASELINE: Optional[dict] = None
_N_AMOSTRAS_BASELINE: int = 0


def _calcular_psi(esperado: np.ndarray, observado: np.ndarray, buckets: int = 10) -> float:
    esperado = np.clip(esperado, 1e-10, None)
    observado = np.clip(observado, 1e-10, None)
    min_val = min(esperado.min(), observado.min())
    max_val = max(esperado.max(), observado.max())
    bins = np.linspace(min_val, max_val + 1e-10, buckets + 1)
    e_binned = np.histogram(esperado, bins)[0] / len(esperado)
    o_binned = np.histogram(observado, bins)[0] / len(observado)
    e_binned = np.clip(e_binned, 1e-10, None)
    o_binned = np.clip(o_binned, 1e-10, None)
    return float(np.sum((o_binned - e_binned) * np.log(o_binned / e_binned)))


def _carregar_features() -> Optional[np.ndarray]:
    session = SessionLocal()
    try:
        ofertas = session.query(Oferta).filter(
            Oferta.spread_curva_bps.isnot(None),
            Oferta.score_atratividade.isnot(None),
        ).all()
        if len(ofertas) < 20:
            return None
        X = []
        for o in ofertas:
            X.append([o.spread_curva_bps or 0, o.score_atratividade or 50, o.volume_mm or 0])
        return np.array(X, dtype=np.float64)
    finally:
        session.close()


def atualizar_baseline():
    global _FEATURES_BASELINE, _N_AMOSTRAS_BASELINE
    X = _carregar_features()
    if X is None or len(X) < 20:
        return
    _FEATURES_BASELINE = {
        "spread_mean": float(X[:, 0].mean()),
        "spread_std": float(X[:, 0].std()),
        "score_mean": float(X[:, 1].mean()),
        "score_std": float(X[:, 1].std()),
        "volume_mean": float(X[:, 2].mean()),
        "distribuicao": X[:, :2].copy(),
    }
    _N_AMOSTRAS_BASELINE = len(X)
    logger.info(f"[Drift] Baseline atualizada: {len(X)} amostras")


def detectar_drift() -> Dict[str, Any]:
    global _FEATURES_BASELINE
    if _FEATURES_BASELINE is None:
        atualizar_baseline()
        return {"status": "baseline_inicial", "n_amostras": _N_AMOSTRAS_BASELINE}

    X = _carregar_features()
    if X is None or len(X) < 20:
        return {"status": "dados_insuficientes"}

    baseline_dist = _FEATURES_BASELINE["distribuicao"]
    atual_dist = X[:, :2]

    psi_spread = _calcular_psi(baseline_dist[:, 0], atual_dist[:, 0])
    psi_score = _calcular_psi(baseline_dist[:, 1], atual_dist[:, 1])

    alerts = []
    if psi_spread > 0.25:
        alerts.append(f"Spread BPS: PSI={psi_spread:.3f} (CRÍTICO, >0.25)")
    elif psi_spread > 0.10:
        alerts.append(f"Spread BPS: PSI={psi_spread:.3f} (ALERTA, >0.10)")

    if psi_score > 0.25:
        alerts.append(f"Score: PSI={psi_score:.3f} (CRÍTICO, >0.25)")
    elif psi_score > 0.10:
        alerts.append(f"Score: PSI={psi_score:.3f} (ALERTA, >0.10)")

    return {
        "status": "alerta" if alerts else "normal",
        "n_amostras": len(X),
        "n_baseline": _N_AMOSTRAS_BASELINE,
        "psi_spread": round(psi_spread, 4),
        "psi_score": round(psi_score, 4),
        "alertas": alerts,
        "recomendacao": "retreinar modelos ML" if psi_spread > 0.25 or psi_score > 0.25 else "monitorar",
    }
