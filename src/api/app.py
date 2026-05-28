from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from datetime import date, datetime
from urllib.parse import unquote
from typing import List, Optional

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from ..analytics.anomalies import detectar_anomalia, listar_anomalias, treinar_deteccao_anomalias
from ..analytics.derivados import metricas_derivados
from ..analytics.matching import PerfilInvestidor, calcular_match
from ..analytics.produto_map import normalizar_produto
from ..analytics.score_ml import treinar_modelo
from ..analytics.score_xgb import explicar_xgboost, prever_xgboost, treinar_xgboost
from ..config import settings
from ..db.engine import get_session, init_db
from ..db.models import AlertaCompetitivo, MacroDiaria, Oferta
from .auth import verificar_api_key
from .metrics import export_metrics
from .middleware import RateLimitMiddleware
from .schemas import (
    GraphRAGQueryRequest,
    HealthResponse,
    MacroResponse,
    MatchResponse,
    Oferta360Response,
    OfertaResponse,
    PipelineRunResponse,
    StatsResponse,
)

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    try:
        from ..collectors.scheduler import iniciar_scheduler
        iniciar_scheduler()
        logger.info("[App] Scheduler de coleta automatica iniciado")
    except Exception as e:
        logger.warning("[App] Scheduler nao pode ser iniciado: %s", e)
    yield
    try:
        from ..collectors.scheduler import parar_scheduler
        parar_scheduler()
        logger.info("[App] Scheduler parado")
    except Exception as e:
        logger.warning("[App] Erro ao parar scheduler: %s", e)


app = FastAPI(
    title="BTG Intelligence API",
    version="0.6.0",
    description="API para consulta de ofertas primarias, matching por perfil, ML score e deteccao de anomalias",
    contact={"name": "BTG Intelligence", "url": "https://btgintelligence.com"},
    license_info={"name": "Proprietario"},
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.CORS_ORIGINS.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RateLimitMiddleware, max_requests=60, window_seconds=60)


def _qualidade_dados(o: Oferta) -> str:
    conf = o.score_confianca
    if not o.taxa_raw:
        return "baixa"
    if conf is None:
        return "media"
    if conf < 55:
        return "baixa"
    if conf < 80:
        return "media"
    return "alta"


def _texto(valor) -> str | None:
    return str(valor) if valor is not None else None


def _oferta_response(o: Oferta, db: Session | None = None) -> OfertaResponse:
    meta = o.metadata_json if isinstance(o.metadata_json, dict) else {}
    derivados = meta.get("derivados") if isinstance(meta.get("derivados"), dict) else {}
    metricas = meta.get("metricas_derivados") or metricas_derivados(meta)
    prazo_str = _texto(getattr(o, "vencimento", None))
    data_inicio_str = _texto(getattr(o, "data_emissao", None))
    urgencia = None
    if prazo_str:
        try:
            venc = datetime.strptime(prazo_str.split("T")[0], "%Y-%m-%d") if "T" in prazo_str else datetime.strptime(prazo_str, "%Y-%m-%d")
            dias_restantes = (venc - datetime.now()).days
            urgencia = "Alta" if dias_restantes < 90 else ("Media" if dias_restantes < 365 else "Baixa")
        except (ValueError, TypeError):
            pass

    return OfertaResponse(
        codigo=o.codigo or "", emissor=o.emissor or "", produto=normalizar_produto(o.produto or ""),
        indexador=o.indexador or "", taxa_raw=o.taxa_raw or "", rating=o.rating,
        urgencia=urgencia, prazo=prazo_str, data_inicio=data_inicio_str,
        coordenador=o.coordenador, score=o.score_atratividade,
        score_confianca=o.score_confianca, qualidade_dados=_qualidade_dados(o),
        taxa_observada=not getattr(o, 'is_taxa_estimada', False),
        spread_bps=o.spread_curva_bps, volume_mm=o.volume_mm,
        vencimento=o.vencimento or "", fonte=o.fonte,
        taxa_cdi=o.taxa_cdi, taxa_ipca=o.taxa_ipca, taxa_pre=o.taxa_pre,
        taxa_liquida=o.taxa_liquida, cluster=o.cluster_peers,
        is_taxa_estimada=getattr(o, 'is_taxa_estimada', False),
        is_rating_estimado=getattr(o, 'is_rating_estimado', False),
        is_spread_estimado=getattr(o, 'is_spread_estimado', False),
        isin=getattr(o, 'isin', None),
        publico_alvo=getattr(o, 'publico_alvo', None),
        status_ciclo=getattr(o, 'status_ciclo', None),
        volume_pts=getattr(o, 'volume_pts', None),
        lastro_pts=getattr(o, 'lastro_pts', None),
        issuer_presenca_pts=getattr(o, 'issuer_presenca_pts', None),
        prazo_reserva_pts=getattr(o, 'prazo_reserva_pts', None),
        duration_pts=getattr(o, 'duration_pts', None),
        ticker=getattr(o, 'ticker', None),
        segmento_fii=getattr(o, 'segmento_fii', None),
        gestor=getattr(o, 'gestor', None),
        administrador=getattr(o, 'administrador', None),
        patrimonio_mm=getattr(o, 'patrimonio_mm', None),
        dividend_yield=getattr(o, 'dividend_yield', None),
        p_vp=getattr(o, 'p_vp', None),
        preco_oferta=getattr(o, 'preco_oferta', None),
        preco_tela=getattr(o, 'preco_tela', None),
        liquidez_diaria_mm=getattr(o, 'liquidez_diaria_mm', None),
        desconto_premio_tela_pct=getattr(o, 'desconto_premio_tela_pct', None),
        campos_derivados=derivados,
        formulas={campo: info.get("formula") for campo, info in derivados.items() if isinstance(info, dict)},
        insumos_derivados={campo: info.get("insumos") for campo, info in derivados.items() if isinstance(info, dict)},
        conflitos=meta.get("conflitos", []),
        percentual_campos_derivados=metricas.get("percentual_campos_derivados"),
        cnpj=_texto(getattr(o, "cnpj", None)),
        cnpj_emissor=_texto(getattr(o, "cnpj_emissor", None)),
        cnpj_fundo=_texto(getattr(o, "cnpj_fundo", None)),
        razao_social_cnpj=_texto(getattr(o, "razao_social_cnpj", None)),
        nome_fantasia=_texto(getattr(o, "nome_fantasia", None)),
        data_emissao=_texto(getattr(o, "data_emissao", None)),
        data_registro=_texto(getattr(o, "data_registro", None)),
        tipo_oferta=_texto(getattr(o, "tipo_oferta", None)),
        garantias=_texto(getattr(o, "garantias", None)),
        quantidade_total=_texto(getattr(o, "quantidade_total", None)),
        municipio=_texto(getattr(o, "municipio", None)),
        uf=_texto(getattr(o, "uf", None)),
        natureza_juridica=_texto(getattr(o, "natureza_juridica", None)),
        cnae_fiscal_descricao=_texto(getattr(o, "cnae_fiscal_descricao", None)),
        situacao_cadastral=_texto(getattr(o, "situacao_cadastral", None)),
        data_inicio_atividade=_texto(getattr(o, "data_inicio_atividade", None)),
        endereco=_texto(getattr(o, "endereco", None)),
        regime_distribuicao=_texto(getattr(o, "regime_distribuicao", None)),
        mercado_negociacao=_texto(getattr(o, "mercado_negociacao", None)),
        prazo_reserva_dias=getattr(o, "prazo_reserva_dias", None),
        destinacao_recursos=_texto(getattr(o, "destinacao_recursos", None)),
        id_requerimento=_texto(getattr(o, "id_requerimento", None)),
        porte=_texto(getattr(o, "porte", None)),
        capital_social=getattr(o, "capital_social", None),
        data_situacao_cadastral=_texto(getattr(o, "data_situacao_cadastral", None)),
        cep=_texto(getattr(o, "cep", None)),
        especie=_texto(getattr(o, "especie", None)),
        forma=_texto(getattr(o, "forma", None)),
        prazo_dias=_texto(getattr(o, "prazo_dias", None)),
        complementos=meta.get("complementos", {}),
        campo_fontes=meta.get("campo_fontes", {}),
        lacuna_motivos=meta.get("lacuna_motivos", {}),
        fontes_indicadores_fii=meta.get("fontes_indicadores_fii", {}),
        fontes_usadas=meta.get("fontes_expandidas", []),
        metricas_derivados=metricas,
        metricas_documentos=_metricas_documentos(o, db) if db is not None else None,
        campo_candidatos=meta.get("campo_candidatos", {}),
        dados_extras=meta.get("dados_extras", {}),
        campos_preenchidos=_campos_preenchidos(o, meta),
        metadata_json=meta,
    )


def _buscar_oferta(db: Session, codigo: str) -> Oferta | None:
    codigo_normalizado = unquote(codigo)
    return db.query(Oferta).filter(Oferta.codigo == codigo_normalizado).first()


def _campos_preenchidos(o: Oferta, meta: dict) -> dict:
    resultado = {}
    for coluna in Oferta.__table__.columns:
        valor = getattr(o, coluna.name, None)
        if valor not in (None, "", [], {}):
            resultado[coluna.name] = valor.isoformat() if hasattr(valor, "isoformat") else valor
    extras = (meta.get("dados_extras") or {}) if isinstance(meta.get("dados_extras"), dict) else {}
    for chave, valor in extras.items():
        if valor not in (None, "", [], {}) and chave not in resultado:
            resultado[chave] = valor
    return resultado


def _dedup_evidencias(evidencias):
    vistas = set()
    resultado = []
    for e in evidencias:
        chave = (e.oferta_id, e.documento_id, e.campo, e.valor)
        if chave in vistas:
            continue
        vistas.add(chave)
        resultado.append(e)
    return resultado


@app.get("/")
def root():
    return {
        "api": "BTG Intelligence",
        "version": "0.6.0",
        "docs": "/docs",
        "endpoints": {
            "health": "/health",
            "ofertas": "/ofertas",
            "macro": "/macro",
            "macro_calendar": "/macro/calendar",
            "match": "/match",
            "stats": "/stats",
            "ml": "/ml/treinar",
            "graphrag": "/graphrag/query",
            "competitivo": "/competitivo/coverage",
            "competitivo_gaps": "/competitivo/gaps",
            "competitivo_sem_btg": "/competitive/ofertas-sem-btg",
            "competitivo_gaps_btg": "/competitive/gaps-btg-mercado",
            "qualidade": "/qualidade/ofertas",
            "complementos": "/complementos/gerar",
            "xai": "/offer/{codigo}/xai",
            "opportunity": "/offer/{codigo}/opportunity",
            "anomalias_v2": "/offer/{codigo}/anomalias",
            "prospecto_discovery": "/prospecto/discovery/{codigo}",
            "prospecto_download": "/prospecto/baixar/{codigo}",
            "prospecto_extract": "/prospecto/extrair/{codigo}",
        },
    }


@app.get("/health", response_model=HealthResponse)
def health(db: Session = Depends(get_session)):
    db_status = "healthy"
    try:
        from sqlalchemy import text
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "unhealthy"

    ultima_coleta = None
    try:
        from ..db.models import PipelineRun
        ultimo = db.query(PipelineRun).order_by(PipelineRun.criado_em.desc()).first()
        if ultimo and ultimo.criado_em:
            ultima_coleta = ultimo.criado_em.isoformat() if hasattr(ultimo.criado_em, 'isoformat') else str(ultimo.criado_em)
    except Exception:
        pass

    scheduler_ativo = False
    try:
        from ..collectors.scheduler import scheduler
        scheduler_ativo = scheduler is not None and getattr(scheduler, 'running', False)
    except Exception:
        pass

    return HealthResponse(status="ok", version="0.6.0", database=db_status, ultima_coleta=ultima_coleta, scheduler_ativo=scheduler_ativo)


@app.get("/metrics")
def metrics():
    return export_metrics()


@app.get("/ofertas", response_model=List[OfertaResponse])
def listar_ofertas(
    produto: Optional[str] = None,
    emissor: Optional[str] = None,
    indexador: Optional[str] = None,
    isin: Optional[str] = None,
    publico_alvo: Optional[str] = None,
    status_ciclo: Optional[str] = None,
    score_min: float = Query(default=0, ge=0),
    limite: int = Query(default=50, ge=1, le=1000),
    db: Session = Depends(get_session),
    _=Depends(verificar_api_key),
):
    q = db.query(Oferta)
    if produto:
        q = q.filter(Oferta.produto.ilike(produto.lower()))
    if emissor:
        q = q.filter(Oferta.emissor.ilike(f"%{emissor}%"))
    if indexador:
        q = q.filter(Oferta.indexador.ilike(f"%{indexador}%"))
    if isin:
        q = q.filter(Oferta.isin == isin.upper())
    if publico_alvo:
        q = q.filter(Oferta.publico_alvo.ilike(f"%{publico_alvo}%"))
    if status_ciclo:
        q = q.filter(Oferta.status_ciclo == status_ciclo)
    if score_min > 0:
        q = q.filter(Oferta.score_atratividade >= score_min)
    ofertas = q.order_by(Oferta.score_atratividade.is_(None), Oferta.score_atratividade.desc()).limit(limite).all()
    return [_oferta_response(o) for o in ofertas]


@app.get("/ofertas/{codigo}/360", response_model=Oferta360Response)
@app.get("/ofertas/{codigo:path}/360", response_model=Oferta360Response)
def detalhe_oferta_360(codigo: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    o = _buscar_oferta(db, codigo)
    if not o:
        raise HTTPException(404, "Oferta nao encontrada")
    codigo_real = o.codigo

    from ..db.models import Documento, ExtracaoCampo, ScoreLog
    log = db.query(ScoreLog).filter(ScoreLog.oferta_id == codigo_real).order_by(ScoreLog.criado_em.desc()).first()
    docs = db.query(Documento).filter(Documento.oferta_id == codigo_real).all()
    evidencias = _dedup_evidencias(db.query(ExtracaoCampo).filter(ExtracaoCampo.oferta_id == codigo_real).all())

    score_log = {
        "score_total": log.score_total,
        "score_confianca": log.score_confianca,
        "decomposicao": log.decomposicao
    } if log else None

    documentos = [
        {
            "id": d.id,
            "nome_arquivo": d.nome_arquivo,
            "url": d.url,
            "tipo": d.tipo,
            "fonte": d.fonte,
            "metadata": d.metadata_json,
            "inventario_documental": (d.metadata_json or {}).get("inventario_documental") if isinstance(d.metadata_json, dict) else None,
        }
        for d in docs
    ]
    evidencias_lista = [
        {
            "campo": e.campo,
            "valor": e.valor,
            "confianca": e.confianca,
            "pagina": e.pagina,
            "evidencia": e.evidencia,
            "status_revisao": e.status_revisao,
            "documento_id": e.documento_id,
            "metadata": e.metadata_json,
        }
        for e in evidencias
    ]
    prospecto = next((d for d in docs if d.tipo == "prospecto" and d.url), None)

    base = _oferta_response(o, db).model_dump()
    base["score_log"] = score_log
    base["documentos"] = documentos
    base["evidencias"] = evidencias_lista
    base["prospecto_url"] = prospecto.url if prospecto else None
    return Oferta360Response(**base)


@app.get("/ofertas/{codigo}/evidencias")
@app.get("/ofertas/{codigo:path}/evidencias")
def evidencias_oferta(codigo: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    from ..db.models import ExtracaoCampo
    codigo_real = unquote(codigo)
    evidencias = _dedup_evidencias(db.query(ExtracaoCampo).filter(ExtracaoCampo.oferta_id == codigo_real).all())
    return {
        "codigo": codigo_real,
        "total": len(evidencias),
        "evidencias": [
            {
                "campo": e.campo,
                "valor": e.valor,
                "valor_normalizado": e.valor_normalizado,
                "confianca": e.confianca,
                "pagina": e.pagina,
                "evidencia": e.evidencia,
                "status_revisao": e.status_revisao,
                "documento_id": e.documento_id,
                "criado_em": e.criado_em.isoformat() if e.criado_em else None,
            }
            for e in evidencias
        ],
    }


@app.get("/ofertas/{codigo}/briefing")
@app.get("/ofertas/{codigo:path}/briefing")
def briefing_oferta(codigo: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    from ..analytics.recomendacao import gerar_briefing_oferta
    from ..db.models import ExtracaoCampo, ScoreLog

    o = _buscar_oferta(db, codigo)
    if not o:
        raise HTTPException(404, "Oferta nao encontrada")
    codigo_real = o.codigo

    log = db.query(ScoreLog).filter(ScoreLog.oferta_id == codigo_real).order_by(ScoreLog.criado_em.desc()).first()
    evidencias_count = len(_dedup_evidencias(db.query(ExtracaoCampo).filter(ExtracaoCampo.oferta_id == codigo_real).all()))
    oferta = _oferta_response(o).dict()
    oferta["score_atratividade"] = o.score_atratividade
    briefing = gerar_briefing_oferta(
        oferta,
        evidencias_count=evidencias_count,
        score_log={"decomposicao": log.decomposicao} if log else None,
    )
    briefing["evidencias"] = evidencias_count
    return briefing


@app.get("/ofertas/{codigo:path}", response_model=OfertaResponse)
def detalhe_oferta(codigo: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    o = _buscar_oferta(db, codigo)
    if not o:
        raise HTTPException(404, "Oferta nao encontrada")
    return _oferta_response(o, db)


def _campos_esperados(produto: str | None) -> list[str]:
    produto_norm = normalizar_produto(str(produto or ""))
    if produto_norm in {"fii", "fiagro"}:
        return [
            "ticker",
            "emissor",
            "status_ciclo",
            "segmento_fii",
            "gestor",
            "patrimonio_mm",
            "dividend_yield",
            "p_vp",
            "preco_oferta",
            "preco_tela",
            "liquidez_diaria_mm",
            "score_atratividade",
        ]
    return [
        "emissor",
        "produto",
        "status_ciclo",
        "indexador",
        "taxa_raw",
        "spread_curva_bps",
        "vencimento",
        "rating",
        "coordenador",
        "volume_mm",
        "score_atratividade",
    ]


def _valor_presente(valor) -> bool:
    return valor not in (None, "", [], {})


def _fontes_indicadores(o: Oferta) -> dict:
    metadata = o.metadata_json if isinstance(o.metadata_json, dict) else {}
    fontes = metadata.get("fontes_indicadores_fii") or {}
    return fontes if isinstance(fontes, dict) else {}


def _complementos(o: Oferta) -> dict:
    metadata = o.metadata_json if isinstance(o.metadata_json, dict) else {}
    complementos = metadata.get("complementos") or {}
    return complementos if isinstance(complementos, dict) else {}


def _metricas_complementos(complementos: dict) -> dict:
    metricas = complementos.get("metricas") if isinstance(complementos, dict) else {}
    if isinstance(metricas, dict) and metricas:
        return metricas
    areas = complementos.get("areas") if isinstance(complementos, dict) else {}
    if not isinstance(areas, dict) or not areas:
        return {"total_areas": 0, "areas_completas": 0, "areas_vazias": 0, "percentual_areas_completas": 0}
    completas = sum(1 for area in areas.values() if isinstance(area, dict) and area.get("campos"))
    return {
        "total_areas": len(areas),
        "areas_completas": completas,
        "areas_vazias": len(areas) - completas,
        "percentual_areas_completas": round(completas / len(areas), 3),
    }


def _metricas_documentos(o: Oferta, db: Session) -> dict:
    from ..db.models import Documento, ExtracaoCampo

    docs = db.query(Documento).filter(Documento.oferta_id == o.codigo).all()
    if not docs and o.id != o.codigo:
        docs = db.query(Documento).filter(Documento.oferta_id == o.id).all()
    inventarios = [
        (d.metadata_json or {}).get("inventario_documental")
        for d in docs
        if isinstance(d.metadata_json, dict) and (d.metadata_json or {}).get("inventario_documental")
    ]
    analisados = sum(1 for i in inventarios if i.get("status_extracao") in {"analisado", "analisado_sem_evidencia_util"})
    uteis = sum(1 for i in inventarios if i.get("campos_extraidos"))
    evidencias_pdf = db.query(ExtracaoCampo).filter(ExtracaoCampo.oferta_id == o.codigo).count()
    total = len(inventarios) or len(docs)
    return {
        "documentos_total": len(docs),
        "pdfs_inventariados": len(inventarios),
        "pdfs_analisados": analisados,
        "pdfs_com_evidencia_util": uteis,
        "percentual_pdfs_analisados": round(analisados / total, 3) if total else 0,
        "percentual_pdfs_com_evidencia_util": round(uteis / total, 3) if total else 0,
        "lacunas_resolvidas_por_pdf": evidencias_pdf,
    }


@app.get("/qualidade/ofertas")
def qualidade_ofertas(
    produto: Optional[str] = None,
    limite: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_session),
    _=Depends(verificar_api_key),
):
    from ..db.models import ExtracaoCampo

    q = db.query(Oferta)
    if produto:
        q = q.filter(Oferta.produto.ilike(produto.lower()))
    ofertas = q.order_by(Oferta.criado_em.desc()).limit(limite).all()

    linhas = []
    total_campos = 0
    total_presentes = 0
    total_evidencias = 0
    total_complementos = 0
    total_areas = 0
    total_areas_completas = 0
    total_areas_vazias = 0
    for o in ofertas:
        esperados = _campos_esperados(o.produto)
        faltantes = [campo for campo in esperados if not _valor_presente(getattr(o, campo, None))]
        evidencias_count = len(_dedup_evidencias(db.query(ExtracaoCampo).filter(ExtracaoCampo.oferta_id == o.codigo).all()))
        presentes = len(esperados) - len(faltantes)
        total_campos += len(esperados)
        total_presentes += presentes
        total_evidencias += evidencias_count
        complementos = _complementos(o)
        metricas_complementos = _metricas_complementos(complementos)
        if complementos:
            total_complementos += 1
        total_areas += int(metricas_complementos.get("total_areas") or 0)
        total_areas_completas += int(metricas_complementos.get("areas_completas") or 0)
        total_areas_vazias += int(metricas_complementos.get("areas_vazias") or 0)
        meta = o.metadata_json or {}
        comp = meta.get("complementos", {}) or {}
        metricas_docs = _metricas_documentos(o, db)
        linhas.append({
            "codigo": o.codigo,
            "produto": o.produto,
            "emissor": o.emissor,
            "score": o.score_atratividade,
            "completude": round(presentes / len(esperados), 3) if esperados else 0,
            "faltantes": faltantes,
            "fontes_campos": _fontes_indicadores(o),
            "complementos": complementos,
            "tem_complemento": bool(complementos),
            "percentual_areas_completas": metricas_complementos.get("percentual_areas_completas", 0),
            "areas_vazias": metricas_complementos.get("areas_vazias", 0),
            "campos_por_status_complemento": metricas_complementos.get("campos_por_status", {}),
            "evidencias": evidencias_count,
            "qualidade_dados": _qualidade_dados(o),
            "tem_cnpj": bool(meta.get("cnpj") or meta.get("campo_fontes", {}).get("cnpj")),
            "tem_ticker": bool(getattr(o, "ticker", None)),
            "tem_rating": bool(o.rating),
            "tem_taxa_observada": bool(o.taxa_raw),
            "tem_documento_sre": bool(meta.get("id_requerimento")),
            "fontes_usadas": meta.get("fontes_expandidas", []),
            "campos_derivados": meta.get("derivados", {}),
            "conflitos": meta.get("conflitos", []),
            "metricas_derivados": meta.get("metricas_derivados", metricas_derivados(meta)),
            "metricas_documentos": metricas_docs,
        })

    return {
        "total_ofertas": len(ofertas),
        "completude_media": round(total_presentes / total_campos, 3) if total_campos else 0,
        "percentual_com_complemento": round(total_complementos / len(ofertas), 3) if ofertas else 0,
        "percentual_areas_completas": round(total_areas_completas / total_areas, 3) if total_areas else 0,
        "areas_vazias": total_areas_vazias,
        "total_evidencias": total_evidencias,
        "metricas_derivados": _agregar_metricas_derivados(ofertas),
        "metricas_documentos": _agregar_metricas_documentos(ofertas, db),
        "ofertas": linhas,
    }


def _agregar_metricas_derivados(ofertas: list[Oferta]) -> dict:
    total_derivados = 0
    conflitos = 0
    for oferta in ofertas:
        meta = oferta.metadata_json if isinstance(oferta.metadata_json, dict) else {}
        total_derivados += len(meta.get("derivados", {}) or {})
        conflitos += len(meta.get("conflitos", []) or [])
    return {
        "campos_derivados": total_derivados,
        "conflitos": conflitos,
        "media_campos_derivados_por_oferta": round(total_derivados / len(ofertas), 2) if ofertas else 0,
    }


def _agregar_metricas_documentos(ofertas: list[Oferta], db: Session) -> dict:
    metricas = [_metricas_documentos(o, db) for o in ofertas]
    total = sum(m["documentos_total"] for m in metricas)
    analisados = sum(m["pdfs_analisados"] for m in metricas)
    uteis = sum(m["pdfs_com_evidencia_util"] for m in metricas)
    return {
        "documentos_total": total,
        "pdfs_analisados": analisados,
        "pdfs_com_evidencia_util": uteis,
        "percentual_pdfs_analisados": round(analisados / total, 3) if total else 0,
        "percentual_pdfs_com_evidencia_util": round(uteis / total, 3) if total else 0,
    }


@app.post("/complementos/gerar")
def gerar_complementos(
    codigo: Optional[str] = Query(None, description="Codigo da oferta de referencia; quando vazio, processa todas"),
    db: Session = Depends(get_session),
    _=Depends(verificar_api_key),
):
    from ..analytics.complementos import gerar_complementos_universais

    if codigo and not db.query(Oferta).filter(Oferta.codigo == codigo).first():
        raise HTTPException(404, "Oferta nao encontrada")

    macro_row = db.query(MacroDiaria).order_by(MacroDiaria.data.desc()).first()
    macro_dict = {
        "selic_atual": macro_row.selic_atual,
        "ipca_12m": macro_row.ipca_12m,
        "regime_mercado": macro_row.regime_mercado,
        "curva_di": macro_row.curva_di,
    } if macro_row else {}

    q = db.query(Oferta)
    if codigo:
        q = q.filter(Oferta.codigo == codigo)
    ofertas = q.all()
    gerar_complementos_universais(ofertas, macro_dict)
    db.commit()
    return {
        "status": "ok",
        "codigo": codigo,
        "ofertas_processadas": len(ofertas),
    }


@app.get("/macro", response_model=MacroResponse)
def macro(db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    m = db.query(MacroDiaria).order_by(MacroDiaria.data.desc()).first()
    if not m:
        raise HTTPException(404, "Dados macro nao disponiveis")
    return MacroResponse(
        data=m.data.isoformat() if m.data else None,
        selic_atual=m.selic_atual, ipca_12m=m.ipca_12m,
        igpm_12m=m.igpm_12m, regime_mercado=m.regime_mercado,
        curva_di=m.curva_di,
    )


@app.post("/match", response_model=List[MatchResponse])
def match_ofertas(
    perfil: str = Query("moderado", description="conservador, moderado, arrojado, digital, exclusiva, especializada, personalizada"),
    produto: Optional[str] = None,
    score_min: float = Query(default=0, ge=0),
    limite: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_session),
    _=Depends(verificar_api_key),
):
    perfis = {
        "conservador": PerfilInvestidor.conservador,
        "moderado": PerfilInvestidor.moderado,
        "arrojado": PerfilInvestidor.arrojado,
        "digital": PerfilInvestidor.digital,
        "exclusiva": PerfilInvestidor.exclusiva,
        "especializada": PerfilInvestidor.especializada,
        "personalizada": PerfilInvestidor.personalizada,
    }
    if perfil not in perfis:
        raise HTTPException(400, f"Perfil invalido: {perfil}. Use: conservador, moderado, arrojado")

    q = db.query(Oferta).filter(Oferta.score_atratividade.isnot(None))
    if produto:
        q = q.filter(Oferta.produto.ilike(produto.lower()))
    if score_min > 0:
        q = q.filter(Oferta.score_atratividade >= score_min)
    ofertas = q.order_by(Oferta.score_atratividade.desc()).limit(limite * 2).all()

    p = perfis[perfil]()
    matches = []
    for o in ofertas:
        oferta_dict = {
            "produto": o.produto, "indexador": o.indexador,
            "taxa_raw": o.taxa_raw, "rating": o.rating,
            "vencimento": o.vencimento or "", "codigo": o.codigo,
        }
        m = calcular_match(oferta_dict, p)
        matches.append(MatchResponse(
            codigo=o.codigo, emissor=o.emissor, produto=o.produto,
            score_oferta=o.score_atratividade, match_score=m["match_score"],
            match_label=m["match_label"], rejeicoes=m["rejeicoes"],
            avisos=m["avisos"],
        ))

    matches.sort(key=lambda x: x.match_score, reverse=True)
    return matches[:limite]


@app.get("/stats", response_model=StatsResponse)
def stats(db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    try:
        init_db()
        total = db.query(Oferta).count()
        com_score = db.query(Oferta).filter(Oferta.score_atratividade.isnot(None)).count()
        media = db.query(Oferta).filter(Oferta.score_atratividade.isnot(None)).with_entities(
            Oferta.score_atratividade
        ).all()
        media_score = sum(m[0] for m in media) / len(media) if media else 0

        ultima_coleta = None
        from ..db.models import PipelineRun
        ultimo = db.query(PipelineRun).order_by(PipelineRun.criado_em.desc()).first()
        if ultimo and ultimo.criado_em:
            ultima_coleta = ultimo.criado_em.isoformat() if hasattr(ultimo.criado_em, 'isoformat') else str(ultimo.criado_em)

        return StatsResponse(total_ofertas=total, com_score=com_score, score_medio=round(media_score, 1), ultima_coleta=ultima_coleta)
    except Exception as e:
        logger.exception("[API] Falha em /stats")
        raise HTTPException(status_code=500, detail="Falha ao carregar estatisticas") from e


@app.post("/ml/treinar")
def ml_treinar(_=Depends(verificar_api_key)):
    r_xgb = treinar_xgboost()
    r_ml = treinar_modelo()
    r_anom = treinar_deteccao_anomalias()
    return {"xgboost": r_xgb, "score_ml": r_ml, "anomalias": r_anom}


@app.post("/ml/prever/{codigo}")
def ml_prever(codigo: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    o = db.query(Oferta).filter(Oferta.codigo == codigo).first()
    if not o:
        raise HTTPException(404, "Oferta nao encontrada")
    oferta_dict = {
        "spread_bps": o.spread_curva_bps, "rating": o.rating,
        "volume_mm": o.volume_mm, "produto": o.produto,
        "score_atratividade": o.score_atratividade,
    }
    xgb = prever_xgboost(oferta_dict)
    anom = detectar_anomalia({**oferta_dict, "score_total": o.score_atratividade})
    return {"codigo": codigo, "xgboost": xgb, "anomalia": anom, "score_atual": o.score_atratividade}


@app.post("/pipeline/run")
async def pipeline_run(
    data_inicio: Optional[str] = Query(None),
    data_fim: Optional[str] = Query(None),
    force: bool = Query(default=False),
    _=Depends(verificar_api_key),
):
    from ..agents.gestor import run_pipeline
    di = date.fromisoformat(data_inicio) if data_inicio else None
    df = date.fromisoformat(data_fim) if data_fim else None
    resultado = await run_pipeline(data_inicio=di, data_fim=df, force=force)
    return PipelineRunResponse(
        data_inicio=str(di or resultado.get("data_inicio", "")),
        status=resultado.get("status", "concluido"),
        n_ofertas=len(resultado.get("ofertas", [])),
        n_erros=len(resultado.get("erros", [])),
    )


@app.get("/pipeline/historico", response_model=List[PipelineRunResponse])
def pipeline_historico(
    limite: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_session),
    _=Depends(verificar_api_key),
):
    try:
        init_db()
        from ..db.models import PipelineRun
        runs = db.query(PipelineRun).order_by(PipelineRun.criado_em.desc()).limit(limite).all()
        return [PipelineRunResponse(
            id=r.id, data_inicio=r.data_inicio.isoformat() if r.data_inicio else None,
            duracao_segundos=r.duracao_segundos, n_ofertas=r.n_ofertas,
            n_erros=r.n_erros, status=r.status,
            criado_em=r.criado_em.isoformat() if r.criado_em else None,
        ) for r in runs]
    except Exception as e:
        logger.exception("[API] Falha em /pipeline/historico")
        raise HTTPException(status_code=500, detail="Falha ao carregar historico do pipeline") from e


@app.get("/ml/anomalias")
def ml_anomalias(limite: int = Query(default=20, ge=1, le=100), _=Depends(verificar_api_key)):
    return {"anomalias": listar_anomalias(limite)}


@app.get("/ml/explicar/{codigo}")
def ml_explicar(codigo: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    o = db.query(Oferta).filter(Oferta.codigo == codigo).first()
    if not o:
        raise HTTPException(404)
    oferta_dict = {
        "spread_bps": o.spread_curva_bps, "rating": o.rating,
        "volume_mm": o.volume_mm, "produto": o.produto,
    }
    return explicar_xgboost(oferta_dict)


@app.get("/analytics/score/{codigo:path}/historico")
def analytics_score_historico(
    codigo: str,
    limite: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_session),
    _=Depends(verificar_api_key),
):
    from ..db.models import ScoreLog

    codigo_real = unquote(codigo)
    logs = db.query(ScoreLog).filter(ScoreLog.oferta_id == codigo_real).order_by(ScoreLog.criado_em.desc()).limit(limite).all()
    return {
        "codigo": codigo_real,
        "total": len(logs),
        "historico": [
            {
                "id": log.id,
                "score_total": log.score_total,
                "score_confianca": log.score_confianca,
                "decomposicao": log.decomposicao,
                "componentes": {
                    "premio_curva": log.premio_curva,
                    "rating_pts": log.rating_pts,
                    "garantia_pts": log.garantia_pts,
                    "liquidez_pts": log.liquidez_pts,
                    "volume_pts": log.volume_pts,
                    "lastro_pts": log.lastro_pts,
                    "issuer_presenca_pts": log.issuer_presenca_pts,
                    "timing_pts": log.timing_pts,
                    "origem_pts": log.origem_pts,
                    "complexidade_pts": log.complexidade_pts,
                    "prazo_reserva_pts": log.prazo_reserva_pts,
                    "duration_pts": log.duration_pts,
                },
                "criado_em": log.criado_em.isoformat() if log.criado_em else None,
            }
            for log in logs
        ],
    }


@app.get("/webhook/whatsapp")
def whatsapp_webhook_verify(
    hub_mode: str = Query(None, alias="hub.mode"),
    hub_verify_token: str = Query(None, alias="hub.verify_token"),
    hub_challenge: str = Query(None, alias="hub.challenge"),
):
    if hub_mode == "subscribe" and hub_verify_token == settings.WHATSAPP_WEBHOOK_VERIFY_TOKEN:
        return str(hub_challenge)
    raise HTTPException(403, "Verification failed")


@app.post("/graphrag/query")
def graphrag_query(payload: GraphRAGQueryRequest, _=Depends(verificar_api_key)):
    from ..vectorstore.graphrag import get_graphrag
    g = get_graphrag()
    return {"resposta": g.graph_query(payload.query)}


@app.get("/search")
def search_ofertas(
    q: str = Query(..., min_length=2),
    produto: Optional[str] = Query(None),
    score_min: float = Query(default=0, ge=0),
    limite: int = Query(default=10, ge=1, le=50),
    _=Depends(verificar_api_key),
):
    from ..vectorstore.qdrant_store import buscar_ofertas_similares
    filtros = {}
    if produto:
        filtros["produto"] = produto
    resultados = buscar_ofertas_similares(q, filtros=filtros, limite=limite, score_min=score_min / 100.0)
    return resultados


@app.get("/ml/drift")
def ml_drift(_=Depends(verificar_api_key)):
    from ..analytics.drift_monitor import detectar_drift
    return detectar_drift()


@app.post("/ml/drift/refresh")
def ml_drift_refresh(_=Depends(verificar_api_key)):
    from ..analytics.drift_monitor import atualizar_baseline
    atualizar_baseline()
    return {"status": "baseline_atualizada"}


@app.get("/competitivo/coverage")
def competitive_coverage(_=Depends(verificar_api_key)):
    from ..analytics.competitive_intel import coverage_map
    return coverage_map()


@app.get("/competitivo/gaps")
def competitive_gaps(_=Depends(verificar_api_key)):
    from ..analytics.competitive_intel import gap_analysis
    return {"gaps": gap_analysis()}


@app.get("/competitivo/share")
def competitive_share(_=Depends(verificar_api_key)):
    from ..analytics.competitive_intel import market_share
    return market_share()


@app.get("/competitivo/pricing")
def competitive_pricing(_=Depends(verificar_api_key)):
    from ..analytics.competitive_intel import pricing_heatmap
    return {"pricing": pricing_heatmap()}


@app.post("/backfill")
def backfill(
    reconciliar: bool = Query(default=False, description="Reconciliar extracoes antes do backfill"),
    _=Depends(verificar_api_key),
):
    from scripts.backfill_complementos import backfill_complementos
    logger.info("[Backfill] Iniciando geracao de complementos para todas as ofertas")
    relatorio = backfill_complementos(reconciliar=reconciliar)
    return relatorio


@app.post("/enriquecer")
def enriquecer(
    incluir_jina: bool = Query(default=False, description="Incluir ofertas jina no enriquecimento"),
    force: bool = Query(default=False, description="Forcar re-enriquecimento"),
    _=Depends(verificar_api_key),
):
    from scripts.enriquecer_ofertas import enriquecer_todas_ofertas
    logger.info("[Enriquecer] Iniciando enriquecimento em massa")
    relatorio = enriquecer_todas_ofertas(force=force, incluir_jina=incluir_jina)
    return relatorio


@app.get("/offer/{codigo:path}/xai")
def offer_xai(codigo: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    from ..analytics.xai_explainer import obter_xai_para_oferta
    from ..analytics.score import calcular_score
    o = _buscar_oferta(db, codigo)
    if not o:
        raise HTTPException(404, "Oferta nao encontrada")
    resp = _oferta_response(o)
    oferta_dict = resp.model_dump()
    oferta_dict["score_atratividade"] = o.score_atratividade
    xai = obter_xai_para_oferta(oferta_dict)
    meta = o.metadata_json if isinstance(o.metadata_json, dict) else {}
    return {
        "codigo": o.codigo,
        "emissor": o.emissor,
        "produto": o.produto,
        "xai": xai,
        "score": o.score_atratividade,
        "taxa_estimada": getattr(o, "is_taxa_estimada", False),
        "fontes": {
            "curva_di": "BCB SGS",
            "premio_credito": "ANBIMA Secundário",
            "sentiment": "CVM IPE + RSS",
            "rating": o.rating or "N/D",
        },
    }


@app.get("/offer/{codigo:path}/opportunity")
def offer_opportunity(codigo: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    from ..analytics.opportunity_evaluator import avaliar_oportunidade
    o = _buscar_oferta(db, codigo)
    if not o:
        raise HTTPException(404, "Oferta nao encontrada")
    resp = _oferta_response(o)
    oferta_dict = resp.model_dump()
    oferta_dict["score_atratividade"] = o.score_atratividade
    oferta_dict["spread_curva_bps"] = o.spread_curva_bps
    oferta_dict["prazo_meses"] = o.metadata_json.get("prazo_meses") if o.metadata_json else None
    oferta_dict["prazo_reserva_dias"] = o.prazo_reserva_dias
    oportunidade = avaliar_oportunidade(oferta_dict)
    return {
        "codigo": o.codigo,
        "emissor": o.emissor,
        "oportunidade": oportunidade,
    }


@app.get("/offer/{codigo:path}/anomalias")
def offer_anomalias(codigo: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    from ..analytics.anomalies_v2 import detectar_anomalias_v2
    o = _buscar_oferta(db, codigo)
    if not o:
        raise HTTPException(404, "Oferta nao encontrada")
    resp = _oferta_response(o)
    oferta_dict = resp.model_dump()
    oferta_dict["score_total"] = o.score_atratividade
    oferta_dict["spread_bps"] = o.spread_curva_bps
    oferta_dict["prazo_meses"] = o.metadata_json.get("prazo_meses") if o.metadata_json else None
    oferta_dict["produto"] = o.produto
    oferta_dict["indexador"] = o.indexador
    oferta_dict["rating"] = o.rating
    anomalias = detectar_anomalias_v2(oferta_dict)
    return {"codigo": o.codigo, "total": len(anomalias), "anomalias": anomalias}


@app.get("/analytics/backtest")
def analytics_backtest(
    threshold_alto: float = Query(default=70.0, ge=0, le=100),
    threshold_baixo: float = Query(default=40.0, ge=0, le=100),
    _=Depends(verificar_api_key),
):
    from ..analytics.backtest import backtest_score
    return backtest_score(threshold_alto=threshold_alto, threshold_baixo=threshold_baixo)


@app.post("/analytics/relatorio")
def analytics_relatorio(
    tipo: str = Query(default="research", description="Tipo: research ou carteira"),
    limite: int = Query(default=40, ge=1, le=200),
    _=Depends(verificar_api_key),
):
    if tipo == "research":
        from ..analytics.relatorio import gerar_relatorio_research
        caminho = gerar_relatorio_research()
        return {"status": "ok", "caminho": caminho, "tipo": "research"}
    return {"status": "erro", "mensagem": "Tipo de relatorio nao suportado: " + tipo}


@app.get("/offer/{codigo:path}/sentiment")
def offer_sentiment(codigo: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    from ..analytics.sentiment import analisar_sentimento
    o = _buscar_oferta(db, codigo)
    if not o:
        raise HTTPException(404, "Oferta nao encontrada")
    if not o.emissor:
        return {"codigo": o.codigo, "emissor": None, "sentimento": None}
    sentimento = analisar_sentimento(o.emissor)
    return {"codigo": o.codigo, "emissor": o.emissor, "sentimento": sentimento}


@app.get("/macro/calendar")
def macro_calendar(_=Depends(verificar_api_key)):
    from ..collectors.calendar_macro import obter_calendario_macro
    from ..collectors.calendar_br import obter_feriados_b3
    eventos = obter_calendario_macro(dias=30)
    feriados = obter_feriados_b3()
    return {"total": len(eventos), "eventos": eventos, "feriados_b3": feriados}


@app.get("/competitive/ofertas-sem-btg")
def competitive_ofertas_sem_btg(_=Depends(verificar_api_key)):
    from ..analytics.competitive_intel import ofertas_sem_btg
    return {"ofertas": ofertas_sem_btg(), "total": len(ofertas_sem_btg())}


@app.get("/competitive/gaps-btg-mercado")
def competitive_gaps_btg_mercado(_=Depends(verificar_api_key)):
    from ..analytics.competitive_intel import gap_btg_vs_mercado
    return {"gaps": gap_btg_vs_mercado()}


@app.get("/competitive/taxa-media/{indexador}")
def competitive_taxa_media(indexador: str, _=Depends(verificar_api_key)):
    from ..analytics.competitive_intel import taxa_media_mercado
    return taxa_media_mercado(indexador)


@app.get("/competitive/historico-emissor/{cnpj}")
def competitive_historico_emissor(cnpj: str, _=Depends(verificar_api_key)):
    from ..analytics.competitive_intel import historico_taxa_emissor
    return {"cnpj": cnpj, "ofertas": historico_taxa_emissor(cnpj)}


@app.get("/competitive/secundario/{tipo}")
def competitive_secundario(tipo: str = "cri", _=Depends(verificar_api_key)):
    from ..collectors.anbima_secundario import obter_taxas_secundario
    dados = obter_taxas_secundario(tipo=tipo)
    return {"tipo": tipo, "total": len(dados) if dados else 0, "taxas": dados or []}


@app.get("/macro/tesouro")
def macro_tesouro(_=Depends(verificar_api_key)):
    from ..collectors.tesouro import coletar_curva_tesouro
    curvas = coletar_curva_tesouro()
    return {"total": len(curvas) if curvas else 0, "curvas": curvas or []}


@app.get("/market/brapi/{ticker}")
def market_brapi(ticker: str, _=Depends(verificar_api_key)):
    from ..collectors.brapi import consultar_indicadores_brapi
    dados = consultar_indicadores_brapi(ticker)
    return {"ticker": ticker.upper(), "dados": dados or {}}


@app.get("/market/fii/{ticker}")
async def market_fii(ticker: str, _=Depends(verificar_api_key)):
    from ..collectors.yahoo_finance import coletar_yahoo_fii

    dados = await coletar_yahoo_fii([ticker])
    ticker_norm = ticker.strip().upper()
    quote = dados.get(ticker_norm)
    if not quote:
        return {"ticker": ticker_norm, "dados": {}, "fonte": "yahoo_finance"}
    return {
        "ticker": ticker_norm,
        "fonte": quote.fonte,
        "dados": {
            "preco": quote.preco,
            "dividend_yield": quote.dividend_yield,
            "p_vp": quote.p_vp,
            "patrimonio_mm": quote.patrimonio_mm,
            "volume_medio": quote.volume_medio,
            "market_cap": quote.market_cap,
            "beta": quote.beta,
            "dividend_date": quote.dividend_date,
            "ex_dividend_date": quote.ex_dividend_date,
            "fifty_two_week_high": quote.fifty_two_week_high,
            "fifty_two_week_low": quote.fifty_two_week_low,
            "fifty_day_avg": quote.fifty_day_avg,
            "two_hundred_day_avg": quote.two_hundred_day_avg,
            "sector": quote.sector,
            "industry": quote.industry,
            "book_value": quote.book_value,
            "debt_to_equity": quote.debt_to_equity,
            "return_on_equity": quote.return_on_equity,
        },
    }


@app.get("/pipeline/scheduler/status")
def scheduler_status(_=Depends(verificar_api_key)):
    from ..collectors.scheduler import status_scheduler
    return status_scheduler()


@app.get("/api/v1/alerts")
def listar_alertas(
    tipo: Optional[str] = Query(None),
    criticidade: Optional[str] = Query(None),
    lido: Optional[bool] = Query(None),
    db: Session = Depends(get_session),
    _=Depends(verificar_api_key),
):
    query = db.query(AlertaCompetitivo)
    if tipo:
        query = query.filter(AlertaCompetitivo.tipo == tipo)
    if criticidade:
        query = query.filter(AlertaCompetitivo.criticidade == criticidade)
    if lido is not None:
        query = query.filter(AlertaCompetitivo.lido == lido)
    alertas = query.order_by(AlertaCompetitivo.timestamp.desc()).all()
    return [
        {
            "id": a.id,
            "tipo": a.tipo,
            "criticidade": a.criticidade,
            "mensagem": a.mensagem,
            "oferta_id": a.oferta_id,
            "oferta_codigo": a.oferta_codigo,
            "oferta_emissor": a.oferta_emissor,
            "valor": a.valor,
            "threshold": a.threshold,
            "detalhes": a.detalhes,
            "timestamp": a.timestamp.isoformat() if a.timestamp else None,
            "lido": a.lido,
            "descartado": a.descartado,
        }
        for a in alertas
    ]


@app.get("/api/v1/alerts/{id}")
def detalhe_alerta(id: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    a = db.query(AlertaCompetitivo).filter(AlertaCompetitivo.id == id).first()
    if not a:
        raise HTTPException(404, "Alerta nao encontrado")
    return {
        "id": a.id,
        "tipo": a.tipo,
        "criticidade": a.criticidade,
        "mensagem": a.mensagem,
        "oferta_id": a.oferta_id,
        "oferta_codigo": a.oferta_codigo,
        "oferta_emissor": a.oferta_emissor,
        "valor": a.valor,
        "threshold": a.threshold,
        "detalhes": a.detalhes,
        "timestamp": a.timestamp.isoformat() if a.timestamp else None,
        "lido": a.lido,
        "descartado": a.descartado,
    }


@app.post("/api/v1/alerts/{id}/read")
def marcar_lido(id: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    a = db.query(AlertaCompetitivo).filter(AlertaCompetitivo.id == id).first()
    if not a:
        raise HTTPException(404, "Alerta nao encontrado")
    a.lido = True
    db.commit()
    return {"ok": True}


@app.post("/api/v1/alerts/{id}/dismiss")
def descartar(id: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    a = db.query(AlertaCompetitivo).filter(AlertaCompetitivo.id == id).first()
    if not a:
        raise HTTPException(404, "Alerta nao encontrado")
    a.descartado = True
    db.commit()
    return {"ok": True}


@app.delete("/api/v1/alerts/{id}")
def remover_alerta(id: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    a = db.query(AlertaCompetitivo).filter(AlertaCompetitivo.id == id).first()
    if not a:
        raise HTTPException(404, "Alerta nao encontrado")
    db.delete(a)
    db.commit()
    return {"ok": True}


@app.post("/prospecto/discovery/{codigo}")
def prospecto_discovery(codigo: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    from ..extractors.prospecto_discovery import descobrir_prospectos
    o = db.query(Oferta).filter(Oferta.codigo == codigo).first()
    if not o:
        raise HTTPException(404, "Oferta nao encontrada")
    meta = o.metadata_json if isinstance(o.metadata_json, dict) else {}
    id_requerimento = getattr(o, "id_requerimento", None) or meta.get("id_requerimento", "")
    url_emissor = meta.get("endereco", "") if "ri" in (meta.get("endereco", "") or "").lower() else None
    if not id_requerimento:
        raise HTTPException(400, "Oferta sem id_requerimento. Nao e possivel buscar prospectos.")
    documentos = descobrir_prospectos(str(id_requerimento), url_emissor)
    return {"codigo": codigo, "id_requerimento": id_requerimento, "documentos": documentos}


@app.post("/prospecto/baixar/{codigo}")
def prospecto_baixar(
    codigo: str,
    url: str = Query(..., description="URL do prospecto para download"),
    db: Session = Depends(get_session),
    _=Depends(verificar_api_key),
):
    from ..extractors.pdf_downloader import baixar_prospecto
    o = db.query(Oferta).filter(Oferta.codigo == codigo).first()
    if not o:
        raise HTTPException(404, "Oferta nao encontrada")
    meta = o.metadata_json if isinstance(o.metadata_json, dict) else {}
    id_requerimento = getattr(o, "id_requerimento", None) or meta.get("id_requerimento", "")
    resultado = baixar_prospecto(url, codigo, str(id_requerimento) if id_requerimento else None)
    if resultado is None:
        raise HTTPException(502, "Falha ao baixar prospecto")
    return {"codigo": codigo, "status": "baixado", "resultado": resultado}


@app.post("/prospecto/extrair/{codigo}")
def prospecto_extrair(
    codigo: str,
    db: Session = Depends(get_session),
    _=Depends(verificar_api_key),
):
    from ..db.models import Documento
    from ..extractors.documentos_pdf import extrair_texto_paginas
    from ..extractors.prospecto_extractor import extrair_termos_prospecto
    from ..extractors.prospecto_validador import validar_extracao

    o = db.query(Oferta).filter(Oferta.codigo == codigo).first()
    if not o:
        raise HTTPException(404, "Oferta nao encontrada")
    docs = db.query(Documento).filter(Documento.oferta_id == codigo).all()
    if not docs:
        raise HTTPException(404, "Nenhum documento encontrado para a oferta")

    resultados = []
    for doc in docs:
        path = f"data/pdfs/{doc.nome_arquivo}"
        paginas = extrair_texto_paginas(path)
        if not paginas:
            continue
        produto = o.produto or "rf"
        extracao = extrair_termos_prospecto(paginas, produto)
        if extracao:
            validacao = validar_extracao(extracao, produto)
            resultados.append({
                "documento_id": doc.id,
                "documento": doc.nome_arquivo,
                "extracao": extracao,
                "validacao": validacao,
            })

    return {"codigo": codigo, "documentos_analisados": len(resultados), "resultados": resultados}


@app.post("/webhook/whatsapp")
async def whatsapp_webhook_handler(request: Request):
    from ..collectors.whatsapp_collector import whatsapp_webhook_handler as parse_webhook
    body = await request.json()
    ofertas = parse_webhook(body)
    if ofertas:
        logger.info(f"[WhatsApp] {len(ofertas)} ofertas extraidas do webhook")
    return {"status": "ok", "ofertas": len(ofertas)}
