from .anomalies import detectar_anomalia, listar_anomalias
from .anomalies_v2 import detectar_anomalias_v2
from .backtest import backtest_score, calcular_fair_value_spread
from .ciclo import inferir_status_ciclo
from .clustering import clusterizar_ofertas
from .derivados import derivar_oferta_db, derivar_oferta_dict, derivar_ofertas_db, metricas_derivados
from .lastro_decoder import decodificar_lastro
from .matching import PerfilInvestidor, calcular_match, rankear_para_perfil
from .math_engine import (
    calcular_premio_credito,
    calcular_spread_vs_benchmark,
    calcular_urgency_score,
    interpolar_vertice_di,
    normalizar_por_percentil,
    to_tea,
)
from .normalizacao import gross_up_ir, normalizar_oferta, normalizar_taxa, spread_vs_curva
from .opportunity_evaluator import avaliar_oportunidade
from .relatorio import gerar_relatorio_carteira, gerar_relatorio_research
from .score import calcular_score
from .score_fii import calcular_score_fii_emissao
from .score_ml import prever_score, treinar_modelo
from .score_rf import calcular_score_rf
from .score_rv import calcular_score_rv
from .score_xgb import prever_xgboost, treinar_xgboost
from .sentiment import analisar_sentimento
from .xai_explainer import (
    decompor_atratividade_rv,
    decompor_emissao_fii,
    decompor_taxa_rf,
    obter_xai_para_oferta,
)

__all__ = [
    "normalizar_taxa", "gross_up_ir", "spread_vs_curva", "normalizar_oferta",
    "calcular_score",
    "calcular_score_rf",
    "calcular_score_rv",
    "calcular_score_fii_emissao",
    "clusterizar_ofertas",
    "PerfilInvestidor", "calcular_match", "rankear_para_perfil",
    "backtest_score", "calcular_fair_value_spread",
    "treinar_modelo", "prever_score",
    "treinar_xgboost", "prever_xgboost",
    "detectar_anomalia", "listar_anomalias",
    "detectar_anomalias_v2",
    "derivar_oferta_dict", "derivar_oferta_db", "derivar_ofertas_db", "metricas_derivados",
    "to_tea", "calcular_premio_credito", "calcular_urgency_score",
    "interpolar_vertice_di", "normalizar_por_percentil", "calcular_spread_vs_benchmark",
    "decompor_taxa_rf", "decompor_atratividade_rv", "decompor_emissao_fii",
    "obter_xai_para_oferta",
    "avaliar_oportunidade",
    "decodificar_lastro",
    "inferir_status_ciclo",
    "analisar_sentimento",
    "gerar_relatorio_carteira", "gerar_relatorio_research",
]
