from __future__ import annotations

import json
from datetime import datetime, timezone

from sqlalchemy import JSON, Boolean, Column, Date, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint


def _utcnow():
    return datetime.now(timezone.utc)

from .engine import Base


class Oferta(Base):
    __tablename__ = "ofertas"

    id = Column(String, primary_key=True)
    codigo = Column(String, unique=True, index=True, nullable=False)
    fonte = Column(String, index=True)
    produto = Column(String, index=True)
    emissor = Column(String, index=True)
    indexador = Column(String)
    taxa_raw = Column(String)
    vencimento = Column(String)
    rating = Column(String, nullable=True)
    coordenador = Column(String, nullable=True)
    volume_mm = Column(Float, nullable=True)
    isin = Column(String, nullable=True, index=True)
    publico_alvo = Column(String, nullable=True)
    status_ciclo = Column(String, nullable=True, index=True)
    data_coleta = Column(DateTime, default=_utcnow)
    url_origem = Column(Text, nullable=True)
    metadata_json = Column(JSON, nullable=True)

    # Flags e Qualidade
    is_taxa_estimada = Column(Boolean, default=False)
    is_rating_estimado = Column(Boolean, default=False)
    is_spread_estimado = Column(Boolean, default=False)
    qualidade_dados = Column(Float, nullable=True)
    staleness_score = Column(Float, nullable=True)
    consistency_score = Column(Float, nullable=True)
    completeness_score = Column(Float, nullable=True)

    # Normalizados
    taxa_cdi = Column(Float, nullable=True)
    taxa_ipca = Column(Float, nullable=True)
    taxa_pre = Column(Float, nullable=True)
    spread_curva_bps = Column(Float, nullable=True)
    taxa_liquida = Column(Float, nullable=True)

    # Score
    score_atratividade = Column(Float, nullable=True)
    score_confianca = Column(Float, nullable=True)
    cluster_peers = Column(Integer, nullable=True)
    volume_pts = Column(Float, nullable=True)
    lastro_pts = Column(Float, nullable=True)
    issuer_presenca_pts = Column(Float, nullable=True)
    prazo_reserva_pts = Column(Float, nullable=True)
    duration_pts = Column(Float, nullable=True)

    # Indicadores especificos de FIIs/ofertas imobiliarias
    ticker = Column(String, nullable=True, index=True)
    segmento_fii = Column(String, nullable=True)
    gestor = Column(String, nullable=True)
    administrador = Column(String, nullable=True)
    patrimonio_mm = Column(Float, nullable=True)
    dividend_yield = Column(Float, nullable=True)
    p_vp = Column(Float, nullable=True)
    preco_oferta = Column(Float, nullable=True)
    preco_tela = Column(Float, nullable=True)
    liquidez_diaria_mm = Column(Float, nullable=True)
    desconto_premio_tela_pct = Column(Float, nullable=True)

    # Campos expandidos (Wave 0)
    cnpj = Column(String, nullable=True)
    cnpj_emissor = Column(String, nullable=True)
    cnpj_fundo = Column(String, nullable=True)
    razao_social_cnpj = Column(String, nullable=True)
    nome_fantasia = Column(String, nullable=True)
    data_emissao = Column(String, nullable=True)
    data_registro = Column(String, nullable=True)
    tipo_oferta = Column(String, nullable=True)
    garantias = Column(String, nullable=True)
    quantidade_total = Column(String, nullable=True)
    municipio = Column(String, nullable=True)
    uf = Column(String, nullable=True)
    natureza_juridica = Column(String, nullable=True)
    cnae_fiscal_descricao = Column(String, nullable=True)
    situacao_cadastral = Column(String, nullable=True)
    data_inicio_atividade = Column(String, nullable=True)
    endereco = Column(String, nullable=True)
    regime_distribuicao = Column(String, nullable=True)
    mercado_negociacao = Column(String, nullable=True)
    prazo_reserva_dias = Column(Integer, nullable=True)
    destinacao_recursos = Column(String, nullable=True)
    id_requerimento = Column(String, nullable=True)
    porte = Column(String, nullable=True)
    capital_social = Column(Float, nullable=True)
    data_situacao_cadastral = Column(String, nullable=True)
    cep = Column(String, nullable=True)
    especie = Column(String, nullable=True)
    forma = Column(String, nullable=True)
    prazo_dias = Column(String, nullable=True)

    criado_em = Column(DateTime, default=_utcnow)
    atualizado_em = Column(DateTime, default=_utcnow, onupdate=_utcnow)


class Documento(Base):
    __tablename__ = "documentos"

    id = Column(String, primary_key=True)
    oferta_id = Column(String, index=True, nullable=True)
    nome_arquivo = Column(String, nullable=True)
    url = Column(Text)
    caminho_local = Column(Text, nullable=True)
    tipo = Column(String, default="documento_emissao")
    emissor = Column(String, nullable=True)
    codigo_oferta = Column(String, nullable=True)
    data_documento = Column(String, nullable=True)
    fonte = Column(String, index=True)
    metadata_json = Column(JSON, nullable=True)

    criado_em = Column(DateTime, default=_utcnow)


class ExtracaoCampo(Base):
    __tablename__ = "extracoes_campos"

    id = Column(Integer, primary_key=True, autoincrement=True)
    documento_id = Column(String, index=True, nullable=True)
    oferta_id = Column(String, index=True, nullable=True)
    campo = Column(String, index=True)
    valor = Column(Text, nullable=True)
    valor_normalizado = Column(Text, nullable=True)
    confianca = Column(Float, nullable=True)
    pagina = Column(Integer, nullable=True)
    evidencia = Column(Text, nullable=True)
    status_revisao = Column(String, default="pendente")
    metadata_json = Column(JSON, nullable=True)
    criado_em = Column(DateTime, default=_utcnow)


class MacroDiaria(Base):
    __tablename__ = "macro_diaria"

    id = Column(Integer, primary_key=True, autoincrement=True)
    data = Column(Date, index=True)
    selic_atual = Column(Float, nullable=True)
    selic_proxima = Column(Float, nullable=True)
    ipca_12m = Column(Float, nullable=True)
    ipca_proximo_12m = Column(Float, nullable=True)
    igpm_12m = Column(Float, nullable=True)
    ptax_dolar = Column(Float, nullable=True)
    regime_mercado = Column(String, nullable=True)
    curva_di = Column(JSON, nullable=True)
    di_overnight = Column(Float, nullable=True)
    inpc_12m = Column(Float, nullable=True)
    igp_di_12m = Column(Float, nullable=True)
    ipc_fipe = Column(Float, nullable=True)
    selic_acumulada_12m = Column(Float, nullable=True)
    producao_industrial = Column(Float, nullable=True)
    taxa_desemprego = Column(Float, nullable=True)
    divida_liquida_sgp = Column(Float, nullable=True)
    resultado_primario = Column(Float, nullable=True)
    controle_credito = Column(Float, nullable=True)
    criado_em = Column(DateTime, default=_utcnow)


class ScoreLog(Base):
    __tablename__ = "score_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    oferta_id = Column(String, index=True)
    score_total = Column(Float)
    score_confianca = Column(Float)
    premio_curva = Column(Float, nullable=True)
    rating_pts = Column(Float, nullable=True)
    garantia_pts = Column(Float, nullable=True)
    liquidez_pts = Column(Float, nullable=True)
    volume_pts = Column(Float, nullable=True)
    lastro_pts = Column(Float, nullable=True)
    issuer_presenca_pts = Column(Float, nullable=True)
    timing_pts = Column(Float, nullable=True)
    origem_pts = Column(Float, nullable=True)
    complexidade_pts = Column(Float, nullable=True)
    prazo_reserva_pts = Column(Float, nullable=True)
    duration_pts = Column(Float, nullable=True)
    decomposicao = Column(JSON, nullable=True)
    criado_em = Column(DateTime, default=_utcnow)


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    data_inicio = Column(Date)
    data_fim = Column(Date)
    duracao_segundos = Column(Float)
    n_ofertas = Column(Integer, default=0)
    n_documentos = Column(Integer, default=0)
    n_erros = Column(Integer, default=0)
    erros = Column(Text, nullable=True)
    baixou_pdfs = Column(Boolean, default=False)
    status = Column(String, default="concluido")
    criado_em = Column(DateTime, default=_utcnow)


class ProspectoPDF(Base):
    __tablename__ = "prospecto_pdf"
    id = Column(Integer, primary_key=True)
    numero_requerimento = Column(String, index=True)
    url_origem = Column(String)
    sha256 = Column(String, unique=True, nullable=False)
    path_local = Column(String)
    tamanho_bytes = Column(Integer)
    codigo_oferta = Column(String, ForeignKey("ofertas.codigo"), index=True)
    criado_em = Column(DateTime, default=_utcnow)


class ProspectoExtracao(Base):
    __tablename__ = "prospecto_extracao"
    id = Column(Integer, primary_key=True)
    pdf_id = Column(Integer, ForeignKey("prospecto_pdf.id"), nullable=False)
    llm_model = Column(String, nullable=False)
    status = Column(String, nullable=False)
    termos_json = Column(JSON)
    validacao_falhas_json = Column(JSON)
    criado_em = Column(DateTime, default=_utcnow)
    __table_args__ = (UniqueConstraint("pdf_id", "llm_model"),)


class FundamentusFII(Base):
    __tablename__ = "fundamentus_fii"

    ticker = Column(String, primary_key=True)
    segmento = Column(String, nullable=True)
    cotacao = Column(Float, nullable=True)
    dividend_yield = Column(Float, nullable=True)
    p_vp = Column(Float, nullable=True)
    vacancia_fisica = Column(Float, nullable=True)
    vacancia_financeira = Column(Float, nullable=True)
    liquidez_diaria = Column(Float, nullable=True)
    patrimonio_liq_mm = Column(Float, nullable=True)
    numero_cotistas = Column(Integer, nullable=True)
    coletado_em = Column(DateTime, default=_utcnow)


class AlertaCompetitivo(Base):
    __tablename__ = "alertas_competitivos"
    id = Column(String, primary_key=True)
    tipo = Column(String, nullable=False)
    criticidade = Column(String, nullable=False)
    mensagem = Column(String, nullable=False)
    oferta_id = Column(String, ForeignKey("ofertas.id"), nullable=True)
    oferta_codigo = Column(String, nullable=True)
    oferta_emissor = Column(String, nullable=True)
    valor = Column(Float, nullable=True)
    threshold = Column(Float, nullable=True)
    detalhes = Column(JSON, nullable=True)
    timestamp = Column(DateTime, default=_utcnow)
    lido = Column(Boolean, default=False)
    descartado = Column(Boolean, default=False)


class ControleAlerta(Base):
    __tablename__ = "controle_alertas"
    chave = Column(String, primary_key=True)
    ultimo_alerta = Column(DateTime, default=_utcnow)
