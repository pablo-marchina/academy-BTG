from __future__ import annotations

import json
import logging
import uuid
from datetime import date, datetime

from ...analytics.ciclo import inferir_status_ciclo
from ...db.engine import SessionLocal, init_db
from ...db.models import Documento, ExtracaoCampo, MacroDiaria, Oferta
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


def node_persistir(state: PipelineState) -> PipelineState:
    init_db()
    session = SessionLocal()
    try:
        for o_dict in state["ofertas"]:
            cod = o_dict.get("codigo") or o_dict.get("id", "")
            meta = _meta_json(o_dict.get("metadata"))

            # DeduplicaÃ§Ã£o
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
                # Preenche apenas o que falta
                if not existente.codigo and cod: existente.codigo = cod
                if not existente.fonte and o_dict.get("fonte"): existente.fonte = o_dict.get("fonte")
                if not existente.produto and o_dict.get("produto"): existente.produto = o_dict.get("produto")
                if not existente.emissor and o_dict.get("emissor"): existente.emissor = o_dict.get("emissor")
                if not existente.indexador and o_dict.get("indexador"): existente.indexador = o_dict.get("indexador")
                if not existente.taxa_raw and o_dict.get("taxa_raw"): existente.taxa_raw = o_dict.get("taxa_raw")
                if not existente.vencimento and o_dict.get("vencimento"): existente.vencimento = o_dict.get("vencimento")
                if not existente.rating and o_dict.get("rating"): existente.rating = o_dict.get("rating")
                if not existente.coordenador and o_dict.get("coordenador"): existente.coordenador = o_dict.get("coordenador")
                if not existente.volume_mm and o_dict.get("volume_mm"): existente.volume_mm = o_dict.get("volume_mm")
                if not existente.url_origem and o_dict.get("url_origem"): existente.url_origem = o_dict.get("url_origem")
                if not existente.isin and o_dict.get("isin"): existente.isin = o_dict.get("isin")
                if not existente.publico_alvo and o_dict.get("publico_alvo"): existente.publico_alvo = o_dict.get("publico_alvo")
                existente.status_ciclo = inferir_status_ciclo({**o_dict, "metadata": meta, "status_ciclo": existente.status_ciclo})

                # Para json metadata, merge keys em vez de sobrescrever
                new_meta = meta
                if not existente.metadata_json:
                    existente.metadata_json = new_meta
                elif isinstance(existente.metadata_json, dict) and isinstance(new_meta, dict):
                    merged = existente.metadata_json.copy()
                    merged.update(new_meta)
                    existente.metadata_json = merged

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
                session.add(o)
        session.commit()
        logger.info(f"[Persistir] {len(state['ofertas'])} ofertas persistidas")

        docs = list(state.get("documentos", []))[:200]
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
                            "sucesso": extracao.get("sucesso"),
                        },
                    ))
            session.commit()
            logger.info(f"[Persistir] {len(extracoes)} extracoes persistidas")

        evidencias_demo = []
        for o_dict in state.get("ofertas", []):
            meta = _meta_json(o_dict.get("metadata"))
            for campo, evidencia in (meta.get("evidencias") or {}).items():
                evidencias_demo.append((o_dict, campo, evidencia))
        if evidencias_demo:
            for o_dict, campo, evidencia in evidencias_demo:
                oferta_id = o_dict.get("codigo") or o_dict.get("id") or ""
                documento_id = f"demo:{o_dict.get('codigo')}"
                if _extracao_existe(session, oferta_id, documento_id, campo):
                    continue
                session.add(ExtracaoCampo(
                    documento_id=documento_id,
                    oferta_id=oferta_id,
                    campo=campo,
                    valor=str(_first(o_dict, _meta_json(o_dict.get("metadata")), campo) or ""),
                    valor_normalizado=str(_first(o_dict, _meta_json(o_dict.get("metadata")), campo) or ""),
                    confianca=0.95,
                    pagina=1,
                    evidencia=str(evidencia),
                    status_revisao="demo",
                    metadata_json={"fonte": "demo_fii"},
                ))
            session.commit()
            logger.info(f"[Persistir] {len(evidencias_demo)} evidencias demo persistidas")
    except Exception as e:
        session.rollback()
        logger.error(f"[Persistir] Erro: {e}")
        state.setdefault("erros", []).append(str(e))
    finally:
        session.close()

    return state
