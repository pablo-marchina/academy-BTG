from __future__ import annotations
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Query, HTTPException, Depends, Request
from typing import Optional, List
from datetime import date

from ..config import settings

logger = logging.getLogger(__name__)
from sqlalchemy.orm import Session

from ..db.engine import init_db, get_session
from ..db.models import Oferta, MacroDiaria
from ..analytics.matching import PerfilInvestidor, calcular_match
from ..analytics.score_xgb import prever_xgboost, treinar_xgboost, explicar_xgboost
from ..analytics.anomalies import detectar_anomalia, listar_anomalias, treinar_deteccao_anomalias
from ..analytics.score_ml import treinar_modelo
from .metrics import export_metrics
from .middleware import RateLimitMiddleware
from .auth import verificar_api_key
from .schemas import (
    OfertaResponse,
    MacroResponse,
    MatchResponse,
    StatsResponse,
    PipelineRunResponse,
    HealthResponse,
    GraphRAGQueryRequest,
)

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="BTG Intelligence API",
    version="0.6.0",
    description="API para consulta de ofertas primarias, matching por perfil, ML score e deteccao de anomalias",
    contact={"name": "BTG Intelligence", "url": "https://btgintelligence.com"},
    license_info={"name": "Proprietario"},
    lifespan=lifespan,
)
app.add_middleware(RateLimitMiddleware, max_requests=60, window_seconds=60)


def _qualidade_dados(o: Oferta) -> str:
    conf = o.score_confianca
    if not o.taxa_raw:
        return "baixa"
    if conf is None:
        return "media"
    if conf < 0.55:
        return "baixa"
    if conf < 0.8:
        return "media"
    return "alta"


def _oferta_response(o: Oferta) -> OfertaResponse:
    return OfertaResponse(
        codigo=o.codigo, emissor=o.emissor, produto=o.produto,
        indexador=o.indexador, taxa_raw=o.taxa_raw, rating=o.rating,
        coordenador=o.coordenador, score=o.score_atratividade,
        score_confianca=o.score_confianca, qualidade_dados=_qualidade_dados(o),
        taxa_observada=bool(o.taxa_raw),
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
    )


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
            "match": "/match",
            "stats": "/stats",
            "ml": "/ml/treinar",
            "graphrag": "/graphrag/query",
            "competitivo": "/competitivo/coverage",
            "qualidade": "/qualidade/ofertas",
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
    return HealthResponse(status="ok", version="0.6.0", database=db_status)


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
    limite: int = Query(default=50, ge=1, le=200),
    db: Session = Depends(get_session),
    _=Depends(verificar_api_key),
):
    q = db.query(Oferta).filter(Oferta.score_atratividade.isnot(None))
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
    ofertas = q.order_by(Oferta.score_atratividade.desc()).limit(limite).all()
    return [_oferta_response(o) for o in ofertas]


@app.get("/ofertas/{codigo}", response_model=OfertaResponse)
def detalhe_oferta(codigo: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    o = db.query(Oferta).filter(Oferta.codigo == codigo).first()
    if not o:
        raise HTTPException(404, "Oferta nao encontrada")
    return _oferta_response(o)


@app.get("/ofertas/{codigo}/360")
def detalhe_oferta_360(codigo: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    o = db.query(Oferta).filter(Oferta.codigo == codigo).first()
    if not o:
        raise HTTPException(404, "Oferta nao encontrada")

    from ..db.models import ScoreLog, Documento, ExtracaoCampo
    log = db.query(ScoreLog).filter(ScoreLog.oferta_id == codigo).order_by(ScoreLog.criado_em.desc()).first()
    docs = db.query(Documento).filter(Documento.oferta_id == codigo).all()
    evidencias = _dedup_evidencias(db.query(ExtracaoCampo).filter(ExtracaoCampo.oferta_id == codigo).all())

    res = _oferta_response(o).dict()
    res["score_log"] = {
        "score_total": log.score_total,
        "score_confianca": log.score_confianca,
        "decomposicao": log.decomposicao
    } if log else None
    res["documentos"] = [{"nome_arquivo": d.nome_arquivo, "url": d.url, "tipo": d.tipo} for d in docs]
    res["evidencias"] = [
        {
            "campo": e.campo,
            "valor": e.valor,
            "confianca": e.confianca,
            "pagina": e.pagina,
            "evidencia": e.evidencia,
            "status_revisao": e.status_revisao,
            "documento_id": e.documento_id,
        }
        for e in evidencias
    ]
    res["metadata_json"] = o.metadata_json
    return res


@app.get("/ofertas/{codigo}/evidencias")
def evidencias_oferta(codigo: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    from ..db.models import ExtracaoCampo
    evidencias = _dedup_evidencias(db.query(ExtracaoCampo).filter(ExtracaoCampo.oferta_id == codigo).all())
    return {
        "codigo": codigo,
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
def briefing_oferta(codigo: str, db: Session = Depends(get_session), _=Depends(verificar_api_key)):
    from ..analytics.recomendacao import gerar_briefing_oferta
    from ..db.models import ExtracaoCampo, ScoreLog

    o = db.query(Oferta).filter(Oferta.codigo == codigo).first()
    if not o:
        raise HTTPException(404, "Oferta nao encontrada")

    log = db.query(ScoreLog).filter(ScoreLog.oferta_id == codigo).order_by(ScoreLog.criado_em.desc()).first()
    evidencias_count = len(_dedup_evidencias(db.query(ExtracaoCampo).filter(ExtracaoCampo.oferta_id == codigo).all()))
    oferta = _oferta_response(o).dict()
    oferta["score_atratividade"] = o.score_atratividade
    briefing = gerar_briefing_oferta(
        oferta,
        evidencias_count=evidencias_count,
        score_log={"decomposicao": log.decomposicao} if log else None,
    )
    briefing["evidencias"] = evidencias_count
    return briefing


def _campos_esperados(produto: str | None) -> list[str]:
    if str(produto or "").lower() == "fii":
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
    for o in ofertas:
        esperados = _campos_esperados(o.produto)
        faltantes = [campo for campo in esperados if not _valor_presente(getattr(o, campo, None))]
        evidencias_count = len(_dedup_evidencias(db.query(ExtracaoCampo).filter(ExtracaoCampo.oferta_id == o.codigo).all()))
        presentes = len(esperados) - len(faltantes)
        total_campos += len(esperados)
        total_presentes += presentes
        total_evidencias += evidencias_count
        linhas.append({
            "codigo": o.codigo,
            "produto": o.produto,
            "emissor": o.emissor,
            "score": o.score_atratividade,
            "completude": round(presentes / len(esperados), 3) if esperados else 0,
            "faltantes": faltantes,
            "evidencias": evidencias_count,
            "qualidade_dados": _qualidade_dados(o),
        })

    return {
        "total_ofertas": len(ofertas),
        "completude_media": round(total_presentes / total_campos, 3) if total_campos else 0,
        "total_evidencias": total_evidencias,
        "ofertas": linhas,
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
    total = db.query(Oferta).count()
    com_score = db.query(Oferta).filter(Oferta.score_atratividade.isnot(None)).count()
    media = db.query(Oferta).filter(Oferta.score_atratividade.isnot(None)).with_entities(
        Oferta.score_atratividade
    ).all()
    media_score = sum(m[0] for m in media) / len(media) if media else 0
    return StatsResponse(total_ofertas=total, com_score=com_score, score_medio=round(media_score, 1))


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
    demo: bool = Query(default=False),
    _=Depends(verificar_api_key),
):
    from ..agents.gestor import run_pipeline
    from datetime import date
    di = date.fromisoformat(data_inicio) if data_inicio else None
    df = date.fromisoformat(data_fim) if data_fim else None
    resultado = await run_pipeline(data_inicio=di, data_fim=df, force=force, demo=demo, baixar_pdfs=not demo)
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
    from ..db.models import PipelineRun
    runs = db.query(PipelineRun).order_by(PipelineRun.criado_em.desc()).limit(limite).all()
    return [PipelineRunResponse(
        id=r.id, data_inicio=r.data_inicio.isoformat() if r.data_inicio else None,
        duracao_segundos=r.duracao_segundos, n_ofertas=r.n_ofertas,
        n_erros=r.n_erros, status=r.status,
        criado_em=r.criado_em.isoformat() if r.criado_em else None,
    ) for r in runs]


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


@app.post("/webhook/whatsapp")
async def whatsapp_webhook_handler(request: Request):
    from ..collectors.whatsapp_collector import whatsapp_webhook_handler as parse_webhook
    body = await request.json()
    ofertas = parse_webhook(body)
    if ofertas:
        logger.info(f"[WhatsApp] {len(ofertas)} ofertas extraidas do webhook")
    return {"status": "ok", "ofertas": len(ofertas)}
