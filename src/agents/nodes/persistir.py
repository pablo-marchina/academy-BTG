from __future__ import annotations

import json
import logging
import uuid
from datetime import date, datetime

from ...analytics.consolidacao import FIELD_ALIASES, mesclar_metadata, registrar_candidatos_dict
from ...analytics.ciclo import inferir_status_ciclo
from ...analytics.derivados import derivar_oferta_db
from ...collectors.fii_indicadores import coletar_indicadores_fii_fontes_oficiais
from ...collectors.source_catalog import source_rank
from ...config import settings
from ...db.engine import SessionLocal, init_db
from ...db.models import Documento, ExtracaoCampo, FundamentusFII, MacroDiaria, Oferta
from ..reconciliacao import reconciliar_extracoes
from ..state import PipelineState

logger = logging.getLogger(__name__)


def _meta_json(meta):
    if isinstance(meta, str):
        try:
            return json.loads(meta)
        except json.JSONDecodeError:
            return {"raw": meta}
    try:
        return json.loads(json.dumps(meta or {}, default=str, ensure_ascii=False))
    except (TypeError, ValueError):
        return {}


def _first(o_dict, meta, *keys):
    for key in keys:
        if o_dict.get(key) not in (None, ""):
            return o_dict.get(key)
        if isinstance(meta, dict) and meta.get(key) not in (None, ""):
            return meta.get(key)
    return None


def _datetime_or_none(value):
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value
    if isinstance(value, date):
        return datetime.combine(value, datetime.min.time())
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value)
        except ValueError:
            return None
    return None


def _extracao_existe(session, oferta_id: str, documento_id: str, campo: str) -> bool:
    return session.query(ExtracaoCampo).filter(
        ExtracaoCampo.oferta_id == oferta_id,
        ExtracaoCampo.documento_id == documento_id,
        ExtracaoCampo.campo == campo,
    ).first() is not None


def _run_async(coro):
    import asyncio
    import concurrent.futures

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, coro).result()


def _is_fii_persistido(oferta: Oferta) -> bool:
    return str(oferta.produto or "").lower() in {"fii", "cotas_de_fii", "cotas de fundo de investimento imobiliario"}


def _set_fii_campo(oferta: Oferta, campo: str, valor, fonte: str) -> bool:
    if valor is None or getattr(oferta, campo, None) not in (None, ""):
        return False
    setattr(oferta, campo, valor)
    meta = dict(oferta.metadata_json or {})
    fontes = dict(meta.get("fontes_indicadores_fii") or {})
    fontes[campo] = fonte
    meta["fontes_indicadores_fii"] = fontes
    lacunas = dict(meta.get("lacuna_motivos") or {})
    lacunas.pop(campo, None)
    meta["lacuna_motivos"] = lacunas
    campo_fontes = dict(meta.get("campo_fontes") or {})
    campo_fontes[campo] = {
        "fonte": fonte,
        "documento_id": "",
        "source_rank": 80,
    }
    meta["campo_fontes"] = campo_fontes
    meta["fonte_indicadores_fii"] = fonte
    oferta.metadata_json = meta
    return True


def _enriquecer_fiis_reconciliados(session) -> int:
    ofertas = [
        oferta
        for oferta in session.query(Oferta).all()
        if _is_fii_persistido(oferta) and oferta.ticker
    ]
    tickers = sorted({oferta.ticker for oferta in ofertas if oferta.ticker})
    if not tickers:
        return 0
    try:
        indicadores = _run_async(coletar_indicadores_fii_fontes_oficiais(tickers))
    except Exception as e:
        logger.warning("[Persistir] Falha ao enriquecer FIIs reconciliados: %s", e)
        return 0

    atualizados = 0
    for oferta in ofertas:
        indicador = indicadores.get(str(oferta.ticker or "").upper())
        if not indicador:
            continue
        fonte = indicador.fonte
        for campo in ["segmento_fii", "patrimonio_mm", "dividend_yield", "p_vp", "liquidez_diaria_mm", "preco_tela"]:
            if _set_fii_campo(oferta, campo, getattr(indicador, campo, None), (indicador.fontes or {}).get(campo, fonte)):
                atualizados += 1
    if atualizados:
        session.commit()
    return atualizados


def _persistir_indicadores_fii(session, ofertas: list[dict]) -> int:
    persistidos = 0
    for o_dict in ofertas:
        meta = _meta_json(o_dict.get("metadata"))
        ticker = _first(o_dict, meta, "ticker")
        if not ticker:
            continue
        fontes = meta.get("fontes_indicadores_fii") or {}
        if not fontes and not meta.get("fonte_indicadores_fii"):
            continue
        indicador = FundamentusFII(
            ticker=str(ticker).upper(),
            segmento=_first(o_dict, meta, "segmento_fii", "segmento"),
            cotacao=_first(o_dict, meta, "preco_tela", "preco_mercado"),
            dividend_yield=_first(o_dict, meta, "dividend_yield", "dy", "yield"),
            p_vp=_first(o_dict, meta, "p_vp", "pvp"),
            liquidez_diaria=_first(o_dict, meta, "liquidez_diaria_mm", "liquidez_mm"),
            patrimonio_liq_mm=_first(o_dict, meta, "patrimonio_mm", "patrimonio"),
        )
        session.merge(indicador)
        persistidos += 1
    if persistidos:
        session.commit()
    return persistidos


def _preencher_campos_reais(oferta: Oferta, o_dict: dict, meta: dict) -> None:
    campos = {
        "codigo": o_dict.get("codigo") or o_dict.get("id"),
        "fonte": o_dict.get("fonte"),
        "produto": o_dict.get("produto"),
        "emissor": o_dict.get("emissor"),
        "indexador": o_dict.get("indexador"),
        "taxa_raw": o_dict.get("taxa_raw"),
        "spread_curva_bps": o_dict.get("spread_bps"),
        "vencimento": o_dict.get("vencimento"),
        "rating": o_dict.get("rating"),
        "coordenador": o_dict.get("coordenador"),
        "volume_mm": o_dict.get("volume_mm"),
        "url_origem": o_dict.get("url_origem"),
        "isin": o_dict.get("isin"),
        "publico_alvo": o_dict.get("publico_alvo"),
        "qualidade_dados": o_dict.get("qualidade_dados"),
        "ticker": _first(o_dict, meta, "ticker"),
        "segmento_fii": _first(o_dict, meta, "segmento_fii", "segmento"),
        "gestor": _first(o_dict, meta, "gestor"),
        "administrador": _first(o_dict, meta, "administrador"),
        "patrimonio_mm": _first(o_dict, meta, "patrimonio_mm", "patrimonio"),
        "dividend_yield": _first(o_dict, meta, "dividend_yield", "dy", "yield"),
        "p_vp": _first(o_dict, meta, "p_vp", "pvp"),
        "preco_oferta": _first(o_dict, meta, "preco_oferta"),
        "preco_tela": _first(o_dict, meta, "preco_tela", "preco_mercado"),
        "liquidez_diaria_mm": _first(o_dict, meta, "liquidez_diaria_mm", "liquidez_mm"),
        "desconto_premio_tela_pct": _first(o_dict, meta, "desconto_premio_tela_pct"),
    }
    for campo, valor in campos.items():
        atual = getattr(oferta, campo, None)
        if valor not in (None, "", [], {}) and (
            atual in (None, "", [], {})
            or _valor_generico(atual)
            or _nova_fonte_mais_forte(oferta.metadata_json, meta, campo)
        ):
            setattr(oferta, campo, valor)

    for origem in (o_dict, meta, meta.get("dados_extras", {}) if isinstance(meta.get("dados_extras"), dict) else {}):
        if not isinstance(origem, dict):
            continue
        for chave, valor in origem.items():
            campo = FIELD_ALIASES.get(chave, chave)
            if campo == "metadata" or valor in (None, "", [], {}):
                continue
            if hasattr(oferta, campo):
                atual = getattr(oferta, campo, None)
                if atual in (None, "", [], {}) or _valor_generico(atual) or _nova_fonte_mais_forte(oferta.metadata_json, meta, campo):
                    setattr(oferta, campo, valor)


def _valor_generico(valor) -> bool:
    return str(valor or "").strip().lower() in {"fiduciario", "fiduciário", "de recursos", "administrador", "gestor"}


def _nova_fonte_mais_forte(meta_atual, meta_nova, campo: str) -> bool:
    atual_fontes = (meta_atual or {}).get("campo_fontes") if isinstance(meta_atual, dict) else {}
    nova_fontes = (meta_nova or {}).get("campo_fontes") if isinstance(meta_nova, dict) else {}
    atual_info = atual_fontes.get(campo) if isinstance(atual_fontes, dict) else {}
    nova_info = nova_fontes.get(campo) if isinstance(nova_fontes, dict) else {}
    atual_rank = atual_info.get("source_rank") if isinstance(atual_info, dict) else None
    nova_rank = nova_info.get("source_rank") if isinstance(nova_info, dict) else None
    if nova_rank is None and isinstance(nova_info, dict):
        nova_rank = source_rank(nova_info.get("fonte"))
    if atual_rank is None and isinstance(atual_info, dict):
        atual_rank = source_rank(atual_info.get("fonte"))
    return nova_rank is not None and atual_rank is not None and int(nova_rank) < int(atual_rank)


def node_persistir(state: PipelineState) -> PipelineState:
    init_db()
    session = SessionLocal()
    try:
        for o_dict in state["ofertas"]:
            cod = o_dict.get("codigo") or o_dict.get("id", "")
            meta = _meta_json(o_dict.get("metadata"))
            meta = registrar_candidatos_dict(meta, o_dict, o_dict.get("fonte", "oferta_materializada"), "persistencia")

            # Deduplicacao
            existente = None
            if cod:
                existente = session.query(Oferta).filter(Oferta.codigo==cod).first()
                if not existente:
                    existente = session.query(Oferta).filter(Oferta.id==cod).first()
            if not existente and o_dict.get("emissor"):
                # Fallback match
                existente = session.query(Oferta).filter(
                    Oferta.emissor == o_dict.get("emissor", ""),
                    Oferta.produto == o_dict.get("produto", ""),
                    Oferta.vencimento == o_dict.get("vencimento", ""),
                    Oferta.taxa_raw == o_dict.get("taxa_raw", "")
                ).first()

            if existente:
                _preencher_campos_reais(existente, o_dict, meta)
                existente.status_ciclo = inferir_status_ciclo({**o_dict, "metadata": meta, "status_ciclo": existente.status_ciclo})

                # Para json metadata, merge keys em vez de sobrescrever
                new_meta = meta
                if not existente.metadata_json:
                    existente.metadata_json = new_meta
                elif isinstance(existente.metadata_json, dict) and isinstance(new_meta, dict):
                    existente.metadata_json = mesclar_metadata(existente.metadata_json, new_meta)

                session.add(existente)
            else:
                o = Oferta(
                    id=cod or str(uuid.uuid4()),
                    codigo=cod,
                    fonte=o_dict.get("fonte", ""),
                    produto=o_dict.get("produto", ""),
                    emissor=o_dict.get("emissor", ""),
                    indexador=o_dict.get("indexador", ""),
                    taxa_raw=o_dict.get("taxa_raw", ""),
                    vencimento=o_dict.get("vencimento", ""),
                    rating=o_dict.get("rating"),
                    coordenador=o_dict.get("coordenador"),
                    volume_mm=o_dict.get("volume_mm"),
                    spread_curva_bps=o_dict.get("spread_bps"),
                    status_ciclo=inferir_status_ciclo({**o_dict, "metadata": meta}),
                    data_coleta=_datetime_or_none(o_dict.get("data_coleta")),
                    url_origem=o_dict.get("url_origem", ""),
                    metadata_json=meta,
                    is_taxa_estimada=o_dict.get("is_taxa_estimada", False),
                    is_rating_estimado=o_dict.get("is_rating_estimado", False),
                    is_spread_estimado=o_dict.get("is_spread_estimado", False),
                    qualidade_dados=o_dict.get("qualidade_dados"),
                    ticker=_first(o_dict, meta, "ticker"),
                    segmento_fii=_first(o_dict, meta, "segmento_fii", "segmento"),
                    gestor=_first(o_dict, meta, "gestor"),
                    administrador=_first(o_dict, meta, "administrador"),
                    patrimonio_mm=_first(o_dict, meta, "patrimonio_mm", "patrimonio"),
                    dividend_yield=_first(o_dict, meta, "dividend_yield", "dy", "yield"),
                    p_vp=_first(o_dict, meta, "p_vp", "pvp"),
                    preco_oferta=_first(o_dict, meta, "preco_oferta"),
                    preco_tela=_first(o_dict, meta, "preco_tela", "preco_mercado"),
                    liquidez_diaria_mm=_first(o_dict, meta, "liquidez_diaria_mm", "liquidez_mm"),
                    desconto_premio_tela_pct=_first(o_dict, meta, "desconto_premio_tela_pct"),
                )
                _preencher_campos_reais(o, o_dict, meta)
                session.add(o)
        session.commit()
        logger.info(f"[Persistir] {len(state['ofertas'])} ofertas persistidas")
        fii_persistidos = _persistir_indicadores_fii(session, state.get("ofertas", []))
        if fii_persistidos:
            logger.info("[Persistir] %s indicadores FII persistidos", fii_persistidos)

        docs = list(state.get("documentos", []))[: settings.MAX_DOCS_PERSIST]
        docs_cortados = list(state.get("documentos", []))[settings.MAX_DOCS_PERSIST:]
        if docs_cortados:
            logger.warning(
                "[Persistir] %s documentos nao persistidos por MAX_DOCS_PERSIST=%s",
                len(docs_cortados),
                settings.MAX_DOCS_PERSIST,
            )
        if docs:
            for d_dict in docs:
                doc_id = d_dict.get("id", "") or str(uuid.uuid4())
                d = Documento(
                    id=doc_id,
                    oferta_id=d_dict.get("oferta_id", ""),
                    nome_arquivo=d_dict.get("nome_arquivo", ""),
                    url=d_dict.get("url", ""),
                    caminho_local=d_dict.get("caminho_local"),
                    tipo=d_dict.get("tipo", "documento_emissao"),
                    emissor=d_dict.get("emissor", ""),
                    codigo_oferta=d_dict.get("codigo_oferta", ""),
                    data_documento=d_dict.get("data_documento", ""),
                    fonte=d_dict.get("fonte", ""),
                    metadata_json=_meta_json(d_dict.get("metadata")),
                )
                session.merge(d)
            session.commit()
            logger.info(f"[Persistir] {len(docs)} docs persistidos")

        macro = state.get("macro", {})
        if macro and macro.get("selic_atual"):
            m = MacroDiaria(
                data=state.get("data_fim") or date.today(),
                selic_atual=macro.get("selic_atual"),
                selic_proxima=macro.get("selic_proxima"),
                ipca_12m=macro.get("ipca_12m"),
                ipca_proximo_12m=macro.get("ipca_proximo_12m"),
                igpm_12m=macro.get("igpm_12m"),
                ptax_dolar=macro.get("ptax_dolar"),
                regime_mercado=macro.get("regime_mercado"),
                curva_di=macro.get("curva_di"),
            )
            session.add(m)
            session.commit()

        extracoes = state.get("extracoes", [])
        if extracoes:
            docs_por_caminho = {
                str(d.get("caminho_local")): d
                for d in state.get("documentos", [])
                if d.get("caminho_local")
            }
            for extracao in extracoes:
                extraido = extracao.get("extraido", {}) or {}
                doc = docs_por_caminho.get(str(extracao.get("caminho_pdf")), {})
                documento_id = doc.get("id") or doc.get("codigo_oferta") or ""
                oferta_id = doc.get("oferta_id") or doc.get("codigo_oferta") or extraido.get("isin") or ""
                evidencia_base = (extracao.get("texto_amostra") or "")[:600]
                evidencias_por_campo = extracao.get("evidencias", {}) or {}
                for campo, valor in extraido.items():
                    if campo == "erros" or valor in (None, "", [], False):
                        continue
                    if _extracao_existe(session, oferta_id, documento_id, campo):
                        continue
                    evidencia_campo = evidencias_por_campo.get(campo, {}) if isinstance(evidencias_por_campo, dict) else {}
                    session.add(ExtracaoCampo(
                        documento_id=documento_id,
                        oferta_id=oferta_id,
                        campo=campo,
                        valor=json.dumps(valor, ensure_ascii=False, default=str) if isinstance(valor, (dict, list)) else str(valor),
                        valor_normalizado=str(valor),
                        confianca=extraido.get("confidence_score"),
                        pagina=evidencia_campo.get("pagina"),
                        evidencia=evidencia_campo.get("trecho") or evidencia_base,
                        status_revisao="auto" if extraido.get("confidence_score", 0) >= 0.7 else "pendente",
                        metadata_json={
                            "caminho_pdf": extracao.get("caminho_pdf"),
                            "paginas_extraidas": extracao.get("paginas_extraidas"),
                            "paginas_total": extracao.get("paginas_total"),
                            "paginas_relevantes": extracao.get("paginas_relevantes"),
                            "documento_tipo": extracao.get("documento_tipo"),
                            "sucesso": extracao.get("sucesso"),
                        },
                    ))
                    if oferta_id:
                        oferta = session.query(Oferta).filter(
                            (Oferta.codigo == oferta_id) | (Oferta.id == oferta_id)
                        ).first()
                        if oferta:
                            meta_oferta = dict(oferta.metadata_json or {})
                            meta_oferta = registrar_candidatos_dict(
                                meta_oferta,
                                {campo: valor},
                                doc.get("fonte") or extracao.get("documento_tipo") or "extracao_pdf",
                                "extraido_pdf",
                            )
                            oferta.metadata_json = meta_oferta
            session.commit()
            logger.info(f"[Persistir] {len(extracoes)} extracoes persistidas")
            reconciliadas = reconciliar_extracoes(session)
            logger.info(f"[Persistir] {reconciliadas} campos reconciliados em ofertas")
            fii_campos = _enriquecer_fiis_reconciliados(session)
            if fii_campos:
                logger.info(f"[Persistir] {fii_campos} campos FII enriquecidos apos reconciliacao")
            derivadas = 0
            for oferta_db in session.query(Oferta).all():
                if derivar_oferta_db(oferta_db, state.get("macro", {})):
                    derivadas += 1
            if derivadas:
                session.commit()
                logger.info(f"[Persistir] {derivadas} ofertas com campos derivados atualizados")

    except Exception as e:
        session.rollback()
        logger.error(f"[Persistir] Erro: {e}")
        state.setdefault("erros", []).append(str(e))
    finally:
        session.close()

    return state
