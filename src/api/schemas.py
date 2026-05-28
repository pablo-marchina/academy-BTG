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
    urgencia: Optional[str] = None
    prazo: Optional[str] = None
    data_inicio: Optional[str] = None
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
    cnpj: Optional[str] = None
    cnpj_emissor: Optional[str] = None
    cnpj_fundo: Optional[str] = None
    razao_social_cnpj: Optional[str] = None
    nome_fantasia: Optional[str] = None
    data_emissao: Optional[str] = None
    data_registro: Optional[str] = None
    tipo_oferta: Optional[str] = None
    garantias: Optional[str] = None
    quantidade_total: Optional[str] = None
    municipio: Optional[str] = None
    uf: Optional[str] = None
    natureza_juridica: Optional[str] = None
    cnae_fiscal_descricao: Optional[str] = None
    situacao_cadastral: Optional[str] = None
    data_inicio_atividade: Optional[str] = None
    endereco: Optional[str] = None
    regime_distribuicao: Optional[str] = None
    mercado_negociacao: Optional[str] = None
    prazo_reserva_dias: Optional[int] = None
    destinacao_recursos: Optional[str] = None
    id_requerimento: Optional[str] = None
    porte: Optional[str] = None
    capital_social: Optional[float] = None
    data_situacao_cadastral: Optional[str] = None
    cep: Optional[str] = None
    especie: Optional[str] = None
    forma: Optional[str] = None
    prazo_dias: Optional[str] = None
    complementos: Optional[Any] = None
    campo_fontes: Optional[Any] = None
    lacuna_motivos: Optional[Any] = None
    fontes_indicadores_fii: Optional[Any] = None
    fontes_usadas: Optional[Any] = None
    metricas_derivados: Optional[Any] = None
    metricas_documentos: Optional[Any] = None
    campo_candidatos: Optional[Any] = None
    dados_extras: Optional[Any] = None
    campos_preenchidos: Optional[Any] = None
    metadata_json: Optional[Any] = None


class Oferta360Response(OfertaResponse):
    score_log: Optional[Any] = None
    documentos: list[Any] = []
    evidencias: list[Any] = []
    metadata_json: Optional[Any] = None
    prospecto_url: Optional[str] = None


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
    ultima_coleta: Optional[str] = None


class PipelineRunResponse(BaseModel):
    id: Optional[int] = None
    data_inicio: Optional[str] = None
    duracao_segundos: Optional[float] = None
    n_ofertas: Optional[int] = None
    n_erros: Optional[int] = None
    status: Optional[str] = None
    criado_em: Optional[str] = None


class HealthResponse(BaseModel):
    status: str
    version: str
    database: str
    ultima_coleta: Optional[str] = None
    scheduler_ativo: bool = False


class GraphRAGQueryRequest(BaseModel):
    query: str
