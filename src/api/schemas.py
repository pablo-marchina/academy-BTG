from __future__ import annotations

from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel


class OfertaResponse(BaseModel):
    codigo: str = ""
    emissor: str = ""
    produto: str = ""
    indexador: str = ""
    taxa_raw: str = ""
    rating: Optional[str] = None
    coordenador: Optional[str] = None
    score: Optional[float] = None
    spread_bps: Optional[float] = None
    volume_mm: Optional[float] = None
    vencimento: str = ""
    fonte: str = ""
    taxa_cdi: Optional[float] = None
    taxa_ipca: Optional[float] = None
    taxa_pre: Optional[float] = None
    taxa_liquida: Optional[float] = None
    score_confianca: Optional[float] = None
    qualidade_dados: Optional[str] = None
    taxa_observada: bool = False
    cluster: Optional[int] = None
    is_taxa_estimada: bool = False
    is_rating_estimado: bool = False
    is_spread_estimado: bool = False
    isin: Optional[str] = None
    publico_alvo: Optional[str] = None
    status_ciclo: Optional[str] = None
    volume_pts: Optional[float] = None
    lastro_pts: Optional[float] = None
    issuer_presenca_pts: Optional[float] = None
    prazo_reserva_pts: Optional[float] = None
    duration_pts: Optional[float] = None
    ticker: Optional[str] = None
    segmento_fii: Optional[str] = None
    gestor: Optional[str] = None
    administrador: Optional[str] = None
    patrimonio_mm: Optional[float] = None
    dividend_yield: Optional[float] = None
    p_vp: Optional[float] = None
    preco_oferta: Optional[float] = None
    preco_tela: Optional[float] = None
    liquidez_diaria_mm: Optional[float] = None
    desconto_premio_tela_pct: Optional[float] = None
    campos_derivados: Optional[Any] = None
    formulas: Optional[Any] = None
    insumos_derivados: Optional[Any] = None
    conflitos: Optional[Any] = None
    percentual_campos_derivados: Optional[float] = None


class Oferta360Response(OfertaResponse):
    score_log: Optional[Any] = None
    documentos: list[Any] = []
    metadata_json: Optional[Any] = None


class MacroResponse(BaseModel):
    data: Optional[str] = None
    selic_atual: Optional[float] = None
    ipca_12m: Optional[float] = None
    igpm_12m: Optional[float] = None
    regime_mercado: Optional[str] = None
    curva_di: Optional[Any] = None


class MatchResponse(BaseModel):
    codigo: str
    emissor: str
    produto: str
    score_oferta: Optional[float]
    match_score: float
    match_label: str
    rejeicoes: list[str]
    avisos: list[str]


class StatsResponse(BaseModel):
    total_ofertas: int
    com_score: int
    score_medio: float


class PipelineRunResponse(BaseModel):
    id: int
    data_inicio: Optional[str]
    duracao_segundos: Optional[float]
    n_ofertas: Optional[int]
    n_erros: Optional[int]
    status: Optional[str]
    criado_em: Optional[str]


class HealthResponse(BaseModel):
    status: str
    version: str
    database: str


class GraphRAGQueryRequest(BaseModel):
    query: str
