from .anomalies import detectar_anomalia, listar_anomalias
from .backtest import backtest_score, calcular_fair_value_spread
from .clustering import clusterizar_ofertas
from .derivados import derivar_oferta_db, derivar_oferta_dict, derivar_ofertas_db, metricas_derivados
from .matching import PerfilInvestidor, calcular_match, rankear_para_perfil
from .normalizacao import gross_up_ir, normalizar_oferta, normalizar_taxa, spread_vs_curva
from .score import calcular_score
from .score_ml import prever_score, treinar_modelo
from .score_xgb import prever_xgboost, treinar_xgboost

__all__ = [
    "normalizar_taxa", "gross_up_ir", "spread_vs_curva", "normalizar_oferta",
    "calcular_score",
    "clusterizar_ofertas",
    "PerfilInvestidor", "calcular_match", "rankear_para_perfil",
    "backtest_score", "calcular_fair_value_spread",
    "treinar_modelo", "prever_score",
    "treinar_xgboost", "prever_xgboost",
    "detectar_anomalia", "listar_anomalias",
    "derivar_oferta_dict", "derivar_oferta_db", "derivar_ofertas_db", "metricas_derivados",
]
