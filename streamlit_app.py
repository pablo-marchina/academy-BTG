from __future__ import annotations

import asyncio
from collections import Counter, defaultdict
from typing import Any, Dict

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.config import settings
from src.db.engine import SessionLocal, init_db
from src.db.models import Documento, ExtracaoCampo, MacroDiaria, Oferta

_MAP_PRODUTO = {
    "debenture": "debenture",
    "debentures": "debenture",
    "certificados de recebiveis imobiliarios": "cri",
    "certificados de recebiveis do agronegocio": "cra",
    "recebiveis imobiliarios": "cri",
    "recebiveis do agronegocio": "cra",
    "cotas de fii": "fii",
    "cotas de fip": "fip",
    "cotas de fiagro": "fiagro",
    "cotas de fidc": "fidc",
    "cotas de fif": "fif",
    "cotas de fundos de infra": "fundos_de_infra",
    "notas comerciais": "nota_comercial",
    "nota comercial": "nota_comercial",
    "cedula de produto rural financeira": "cpr_financeira",
    "outros titulos de securitizacao": "securitizacao",
}


def _normalizar_produto(nome: str) -> str:
    p = (nome or "").lower().strip()
    for k, v in _MAP_PRODUTO.items():
        if k in p:
            return v
    return p


def _campos_esperados(produto: str) -> list[str]:
    if produto == "fii":
        return [
            "ticker",
            "emissor",
            "status_ciclo",
            "segmento_fii",
            "gestor",
            "patrimonio_mm",
            "dividend_yield",
            "p_vp",
            "desconto_premio_tela_pct",
            "preco_oferta",
            "preco_tela",
            "liquidez_diaria_mm",
            "score",
        ]
    return [
        "emissor",
        "produto",
        "status_ciclo",
        "indexador",
        "taxa_raw",
        "spread_bps",
        "taxa_liquida",
        "vencimento",
        "prazo_reserva_dias",
        "rating",
        "coordenador",
        "volume_mm",
        "score",
    ]


def _valor_preenchido(valor: Any) -> bool:
    if valor is None:
        return False
    if isinstance(valor, float) and pd.isna(valor):
        return False
    if isinstance(valor, str):
        return valor.strip() != ""
    if isinstance(valor, (list, tuple, set, dict)):
        return len(valor) > 0
    if isinstance(valor, np.ndarray):
        return valor.size > 0
    return True


def _completude(row: dict) -> float:
    esperados = _campos_esperados(row.get("produto", ""))
    presentes = sum(1 for campo in esperados if _valor_preenchido(row.get(campo)))
    return round(presentes / len(esperados), 3) if esperados else 0.0


def _dedup_evidencias_rows(rows) -> list:
    vistas = set()
    resultado = []
    for e in rows:
        chave = (e.oferta_id, e.documento_id, e.campo, e.valor)
        if chave in vistas:
            continue
        vistas.add(chave)
        resultado.append(e)
    return resultado


def _fontes_indicadores(metadata: dict | None) -> dict:
    if not isinstance(metadata, dict):
        return {}
    fontes = metadata.get("fontes_indicadores_fii") or {}
    return fontes if isinstance(fontes, dict) else {}


def _campo_fontes(metadata: dict | None) -> dict:
    if not isinstance(metadata, dict):
        return {}
    fontes = metadata.get("campo_fontes") or {}
    return fontes if isinstance(fontes, dict) else {}


def _lacuna_motivos(metadata: dict | None) -> dict:
    if not isinstance(metadata, dict):
        return {}
    motivos = metadata.get("lacuna_motivos") or {}
    return motivos if isinstance(motivos, dict) else {}


def _complementos(metadata: dict | None) -> dict:
    if not isinstance(metadata, dict):
        return {}
    comp = metadata.get("complementos") or {}
    return comp if isinstance(comp, dict) else {}


def _derivados(metadata: dict | None) -> dict:
    if not isinstance(metadata, dict):
        return {}
    derivados = metadata.get("derivados") or {}
    return derivados if isinstance(derivados, dict) else {}


def _metricas_derivados(metadata: dict | None) -> dict:
    if not isinstance(metadata, dict):
        return {}
    metricas = metadata.get("metricas_derivados") or {}
    return metricas if isinstance(metricas, dict) else {}


def _metricas_complementos(metadata: dict | None) -> dict:
    comp = _complementos(metadata)
    metricas = comp.get("metricas") if isinstance(comp, dict) else {}
    if isinstance(metricas, dict) and metricas:
        campos_status = metricas.get("campos_por_status", {})
        total = sum(campos_status.values()) if campos_status else 0
        observados = campos_status.get("observado", 0)
        conectados = sum(v for k, v in campos_status.items() if str(k).startswith("conectado"))
        observados += conectados
        derivados = campos_status.get("derivado", 0)
        indisponiveis = campos_status.get("indisponivel", 0)
        return {
            "percentual_areas_completas": metricas.get("percentual_areas_completas", 0),
            "areas_vazias": metricas.get("areas_vazias", 0),
            "percentual_observados": round(observados / total * 100, 0) if total > 0 else 0,
            "percentual_derivados": round(derivados / total * 100, 0) if total > 0 else 0,
            "percentual_indisponiveis": round(indisponiveis / total * 100, 0) if total > 0 else 0,
            "campos_por_status": campos_status,
        }
    areas = comp.get("areas") if isinstance(comp, dict) else {}
    if not isinstance(areas, dict) or not areas:
        return {
            "percentual_areas_completas": 0.0,
            "areas_vazias": 0,
            "percentual_observados": 0,
            "percentual_derivados": 0,
            "percentual_indisponiveis": 0,
            "campos_por_status": {},
        }
    completas = sum(1 for area in areas.values() if isinstance(area, dict) and area.get("campos"))
    return {
        "percentual_areas_completas": completas / len(areas),
        "areas_vazias": len(areas) - completas,
        "percentual_observados": 0,
        "percentual_derivados": 0,
        "percentual_indisponiveis": 0,
        "campos_por_status": {},
    }


def _motivo_lacuna(row: dict, campo: str) -> str:
    motivos = row.get("lacuna_motivos") if isinstance(row.get("lacuna_motivos"), dict) else {}
    if motivos.get(campo):
        return motivos[campo]
    if campo in {"ticker", "dividend_yield", "p_vp", "patrimonio_mm", "preco_tela"} and not row.get("ticker"):
        return "ticker nao observado em documento oficial ou B3"
    if row.get("tem_documento_sre"):
        return "documento sem campo aprovado"
    return "fonte nao fornece"


def _serie_numerica(valores: pd.Series) -> pd.Series:
    return pd.to_numeric(valores, errors="coerce")


def _media_formatada(df: pd.DataFrame, coluna: str, formato: str) -> str:
    if df.empty or coluna not in df.columns:
        return "-"
    media = _serie_numerica(df[coluna]).mean()
    return formato.format(media) if pd.notna(media) else "-"


def _valor_display(valor: Any) -> str:
    if not _valor_preenchido(valor):
        return "-"
    if isinstance(valor, float):
        return f"{valor:.2f}".rstrip("0").rstrip(".")
    if isinstance(valor, np.ndarray):
        return ", ".join(str(v) for v in valor.tolist())
    if isinstance(valor, (list, tuple, set)):
        return ", ".join(str(v) for v in valor)
    if isinstance(valor, dict):
        return str(valor)
    return str(valor)


def _metricas_docs_oferta(session, codigo: str, oferta_id: str | None = None) -> dict:
    docs = session.query(Documento).filter(Documento.oferta_id == codigo).all()
    if not docs and oferta_id and oferta_id != codigo:
        docs = session.query(Documento).filter(Documento.oferta_id == oferta_id).all()
    inventarios = [
        (d.metadata_json or {}).get("inventario_documental")
        for d in docs
        if isinstance(d.metadata_json, dict) and (d.metadata_json or {}).get("inventario_documental")
    ]
    analisados = sum(1 for i in inventarios if i.get("status_extracao") in {"analisado", "analisado_sem_evidencia_util"})
    uteis = sum(1 for i in inventarios if i.get("campos_extraidos"))
    total = len(inventarios) or len(docs)
    return {
        "docs_total": len(docs),
        "pdfs_analisados": analisados,
        "pdfs_uteis": uteis,
        "pct_pdfs_analisados": round(analisados / total * 100, 0) if total else 0,
        "pct_pdfs_uteis": round(uteis / total * 100, 0) if total else 0,
    }


def _metricas_docs_lista(docs: list[Documento]) -> dict[str, dict]:
    por_oferta: dict[str, list[Documento]] = defaultdict(list)
    for doc in docs:
        if doc.oferta_id:
            por_oferta[str(doc.oferta_id)].append(doc)
    metricas = {}
    for oferta_id, docs_oferta in por_oferta.items():
        inventarios = [
            (d.metadata_json or {}).get("inventario_documental")
            for d in docs_oferta
            if isinstance(d.metadata_json, dict) and (d.metadata_json or {}).get("inventario_documental")
        ]
        analisados = sum(1 for i in inventarios if i.get("status_extracao") in {"analisado", "analisado_sem_evidencia_util"})
        uteis = sum(1 for i in inventarios if i.get("campos_extraidos"))
        total = len(inventarios) or len(docs_oferta)
        metricas[oferta_id] = {
            "docs_total": len(docs_oferta),
            "pdfs_analisados": analisados,
            "pdfs_uteis": uteis,
            "pct_pdfs_analisados": round(analisados / total * 100, 0) if total else 0,
            "pct_pdfs_uteis": round(uteis / total * 100, 0) if total else 0,
        }
    return metricas


def _contar_evidencias_lista(extracoes: list[ExtracaoCampo]) -> dict[str, int]:
    vistas = set()
    contagem: dict[str, int] = defaultdict(int)
    for e in extracoes:
        chave = (e.oferta_id, e.documento_id, e.campo, e.valor)
        if chave in vistas:
            continue
        vistas.add(chave)
        contagem[str(e.oferta_id)] += 1
    return contagem


st.set_page_config(page_title="BTG Intelligence", layout="wide", initial_sidebar_state="expanded")

CUSTOM_CSS = """
<style>
.stApp { background: #0a0f1e; }
[data-testid="stSidebar"] { background: linear-gradient(180deg, #0d1321 0%, #1a1f35 100%); }
[data-testid="stMetric"] {
  background: rgba(30, 41, 59, 0.7);
  backdrop-filter: blur(12px);
  border: 1px solid rgba(255,255,255,0.1);
  border-radius: 12px;
  padding: 16px;
  box-shadow: 0 4px 20px rgba(0,0,0,0.3);
}
[data-testid="stMetric"] [data-testid="stMetricValue"],
[data-testid="stMetric"] [data-testid="stMetricValue"] > div {
  font-size: clamp(1.35rem, 2vw, 2rem);
  line-height: 1.15;
  overflow: visible;
  text-overflow: clip;
  white-space: normal;
}
[data-testid="stSidebar"] [data-testid="stMetric"] [data-testid="stMetricValue"],
[data-testid="stSidebar"] [data-testid="stMetric"] [data-testid="stMetricValue"] > div {
  font-size: 1.2rem;
}
h1,h2,h3 { color: #e2e8f0 !important; }
.stTabs [data-baseweb="tab-list"] { gap: 4px; }
.stTabs [data-baseweb="tab"] {
  background: rgba(30,41,59,0.5);
  border-radius: 8px 8px 0 0;
  padding: 8px 20px;
  color: #94a3b8;
}
.stTabs [aria-selected="true"] {
  background: rgba(30,41,59,0.9);
  color: #38bdf8;
  border-bottom: 2px solid #38bdf8;
}
[data-testid="stDataFrame"] { font-size: 13px; }
[data-testid="column-config"] { background: transparent; }
</style>
"""

st.markdown(CUSTOM_CSS, unsafe_allow_html=True)


def _classe_qualidade_dados(qualidade, score_confianca, taxa_raw) -> str:
    if isinstance(qualidade, (int, float)):
        valor = float(qualidade)
    elif isinstance(score_confianca, (int, float)):
        valor = float(score_confianca)
    else:
        return "baixa" if not taxa_raw else "media"
    if valor >= 0.8:
        return "alta"
    if valor >= 0.55:
        return "media"
    return "baixa"


@st.cache_data(ttl=300)
def carregar_ofertas(limite: int = 500) -> pd.DataFrame:
    init_db()
    session = SessionLocal()
    try:
        rows = session.query(Oferta).order_by(Oferta.score_atratividade.desc().nullslast()).limit(limite).all()
        codigos = [r.codigo for r in rows if r.codigo]
        ids = [r.id for r in rows if r.id]
        chaves = sorted(set(codigos + ids))
        docs_map = _metricas_docs_lista(
            session.query(Documento).filter(Documento.oferta_id.in_(chaves)).all()
        ) if chaves else {}
        evidencias_map = _contar_evidencias_lista(
            session.query(ExtracaoCampo).filter(ExtracaoCampo.oferta_id.in_(codigos)).all()
        ) if codigos else {}
        data = []
        for r in rows:
            metricas_comp = _metricas_complementos(r.metadata_json)
            data.append(
                {
                    "id": r.id,
                    "codigo": r.codigo,
                    "fonte": r.fonte,
                    "produto": _normalizar_produto(r.produto),
                    "emissor": r.emissor,
                    "indexador": r.indexador,
                    "taxa_raw": r.taxa_raw,
                    "vencimento": r.vencimento,
                    "rating": r.rating,
                    "coordenador": r.coordenador,
                    "volume_mm": r.volume_mm,
                    "status_ciclo": getattr(r, "status_ciclo", None),
                    "score": r.score_atratividade,
                    "score_confianca": r.score_confianca,
                    "spread_bps": r.spread_curva_bps,
                    "taxa_cdi": r.taxa_cdi,
                    "taxa_ipca": r.taxa_ipca,
                    "taxa_liquida": r.taxa_liquida,
                    "cluster": r.cluster_peers,
                    "prazo_reserva_dias": getattr(r, "prazo_reserva_dias", None),
                    "taxa_observada": bool(r.taxa_raw),
                    "qualidade_dados": _classe_qualidade_dados(
                        r.qualidade_dados,
                        r.score_confianca,
                        r.taxa_raw,
                    ),
                    "is_taxa_estimada": getattr(r, "is_taxa_estimada", False),
                    "is_rating_estimado": getattr(r, "is_rating_estimado", False),
                    "ticker": getattr(r, "ticker", None),
                    "segmento_fii": getattr(r, "segmento_fii", None),
                    "dividend_yield": getattr(r, "dividend_yield", None),
                    "p_vp": getattr(r, "p_vp", None),
                    "patrimonio_mm": getattr(r, "patrimonio_mm", None),
                    "preco_oferta": getattr(r, "preco_oferta", None),
                    "preco_tela": getattr(r, "preco_tela", None),
                    "liquidez_diaria_mm": getattr(r, "liquidez_diaria_mm", None),
                    "desconto_premio_tela_pct": getattr(r, "desconto_premio_tela_pct", None),
                    "fontes_indicadores_fii": _fontes_indicadores(r.metadata_json),
                    "campo_fontes": _campo_fontes(r.metadata_json),
                    "lacuna_motivos": _lacuna_motivos(r.metadata_json),
                    "complementos": _complementos(r.metadata_json),
                    "derivados": _derivados(r.metadata_json),
                    "metricas_derivados": _metricas_derivados(r.metadata_json),
                    "conflitos_derivados": (r.metadata_json or {}).get("conflitos", []) if isinstance(r.metadata_json, dict) else [],
                    "tem_complemento": bool((r.metadata_json or {}).get("tem_complemento")),
                    "percentual_areas_completas": metricas_comp.get("percentual_areas_completas", 0),
                    "percentual_observados": metricas_comp.get("percentual_observados", 0),
                    "percentual_derivados": metricas_comp.get("percentual_derivados", 0),
                    "percentual_indisponiveis": metricas_comp.get("percentual_indisponiveis", 0),
                    "areas_vazias": metricas_comp.get("areas_vazias", 0),
                    "campos_por_status_complemento": metricas_comp.get("campos_por_status", {}),
                    "campos_com_fonte": len(_fontes_indicadores(r.metadata_json)) + len(_campo_fontes(r.metadata_json)),
                    "tem_documento_sre": bool((r.metadata_json or {}).get("id_requerimento"))
                    or any(
                        (v or {}).get("fonte") == "cvm_sre_documento"
                        for v in _campo_fontes(r.metadata_json).values()
                        if isinstance(v, dict)
                    ),
                }
            )
            data[-1]["evidencias"] = evidencias_map.get(str(r.codigo), 0)
            metricas_docs = docs_map.get(str(r.codigo)) or docs_map.get(str(r.id)) or {
                "docs_total": 0,
                "pdfs_analisados": 0,
                "pdfs_uteis": 0,
                "pct_pdfs_analisados": 0,
                "pct_pdfs_uteis": 0,
            }
            data[-1].update(metricas_docs)
            data[-1]["completude"] = _completude(data[-1])
        return pd.DataFrame(data)
    finally:
        session.close()


@st.cache_data(ttl=300)
def carregar_macro() -> Dict[str, Any]:
    init_db()
    session = SessionLocal()
    try:
        row = session.query(MacroDiaria).order_by(MacroDiaria.data.desc()).first()
        if row:
            return {
                "data": row.data.isoformat() if row.data else "",
                "selic_atual": row.selic_atual,
                "selic_proxima": row.selic_proxima,
                "ipca_12m": row.ipca_12m,
                "ipca_proximo_12m": row.ipca_proximo_12m,
                "igpm_12m": row.igpm_12m,
                "regime_mercado": row.regime_mercado,
                "curva_di": row.curva_di,
            }
        return {}
    finally:
        session.close()


df = carregar_ofertas()
macro = carregar_macro()

with st.sidebar:
    st.subheader("Macro")
    selic = macro.get("selic_atual")
    ipca = macro.get("ipca_12m")
    col1, col2 = st.columns(2)
    col1.metric("SELIC", f"{selic:.1f}%" if selic else "-", delta_color="inverse")
    col2.metric("IPCA 12m", f"{ipca:.2f}%" if ipca else "-")
    regime = macro.get("regime_mercado", "")
    if regime:
        st.caption(f"Regime: {regime}")
    st.markdown("---")
    st.subheader("Filtros")
    produtos = ["Todos"] + sorted(df["produto"].dropna().unique().tolist()) if not df.empty else ["Todos"]
    produto_sel = st.selectbox("Produto", produtos)
    indexadores = ["Todos"] + sorted(df["indexador"].dropna().unique().tolist()) if not df.empty else ["Todos"]
    indexador_sel = st.selectbox("Indexador", indexadores)
score_min = st.slider("Score min.", 0, 100, 0)
filtro_taxa = st.checkbox("Taxa observada")
filtro_sre = st.checkbox("Com documento SRE")
filtro_fii_ticker = st.checkbox("FII com ticker real")
filtro_exibir_jina = st.checkbox("Mostrar ofertas de plataforma (jina)", value=False)
if st.button("Coletar", use_container_width=True):
        with st.spinner("Pipeline em execucao..."):
            from src.agents.gestor import run_pipeline

            try:
                asyncio.run(run_pipeline())
            except Exception as e:
                st.error(f"Pipeline falhou: {e}")
            st.cache_data.clear()
            st.rerun()

if df.empty:
    st.info("Sem ofertas. Execute uma coleta.")
    st.stop()

df_filtrado = df.copy()
if produto_sel != "Todos":
    df_filtrado = df_filtrado[df_filtrado["produto"] == produto_sel]
if indexador_sel != "Todos":
    df_filtrado = df_filtrado[df_filtrado["indexador"] == indexador_sel]
if score_min > 0:
    df_filtrado = df_filtrado[df_filtrado["score"] >= score_min]
if filtro_taxa and "taxa_observada" in df_filtrado.columns:
    df_filtrado = df_filtrado[df_filtrado["taxa_observada"]]
if filtro_sre and "tem_documento_sre" in df_filtrado.columns:
    df_filtrado = df_filtrado[df_filtrado["tem_documento_sre"]]
if filtro_fii_ticker and "ticker" in df_filtrado.columns:
    df_filtrado = df_filtrado[
        df_filtrado["produto"].isin(["fii"]) & df_filtrado["ticker"].notna() & (df_filtrado["ticker"] != "")
    ]
if not filtro_exibir_jina:
    df_filtrado = df_filtrado[df_filtrado["codigo"].notna() & (df_filtrado["codigo"] != "")]

kpi1, kpi2, kpi3, kpi4, kpi5, kpi6 = st.columns(6)
kpi1.metric("Ofertas", f"{len(df_filtrado)}", f"{len(df_filtrado) - len(df)} vs total" if len(df) > 0 else None)
kpi2.metric("Score Medio", _media_formatada(df_filtrado, "score", "{:.1f}"))
kpi3.metric("Spread Medio", _media_formatada(df_filtrado, "spread_bps", "{:.0f} bps"))
kpi4.metric(
    "Top Rating",
    df_filtrado["rating"].dropna().min()
    if not df_filtrado.empty and df_filtrado["rating"].dropna().shape[0] > 0
    else "-",
)
kpi5.metric(
    "Campos Obs.",
    f"{df_filtrado['percentual_observados'].mean():.0f}%"
    if not df_filtrado.empty and "percentual_observados" in df_filtrado.columns
    else "-",
)
kpi6.metric(
    "Areas completas",
    f"{df_filtrado['percentual_areas_completas'].mean() * 100:.0f}%"
    if not df_filtrado.empty and "percentual_areas_completas" in df_filtrado.columns
    else "-",
)

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(
    [
        "Cockpit",
        "Scoreboard",
        "Curva",
        "Comparar",
        "Qualidade",
        "Chat",
    ]
)

with tab1:
    st.subheader(f"Cockpit - Ofertas ({len(df_filtrado)})")
    cols = [
        "emissor",
        "produto",
        "ticker",
        "status_ciclo",
        "indexador",
        "taxa_raw",
        "dividend_yield",
        "p_vp",
        "patrimonio_mm",
        "preco_oferta",
        "preco_tela",
        "rating",
        "score",
        "completude",
        "evidencias",
        "campos_com_fonte",
        "qualidade_dados",
        "spread_bps",
        "coordenador",
        "fonte",
        "codigo",
    ]
    cols = [c for c in cols if c in df_filtrado.columns]
    display = df_filtrado[cols].copy()
    display["Taxa"] = display["taxa_raw"] if "taxa_raw" in display.columns else "-"
    display = display.drop(columns=[c for c in ["taxa_raw"] if c in display.columns])
    display = display.rename(
        columns={
            "emissor": "Emissor",
            "produto": "Produto",
            "ticker": "Ticker",
            "status_ciclo": "Status",
            "indexador": "Idx",
            "dividend_yield": "DY",
            "p_vp": "P/VP",
            "patrimonio_mm": "Patrimonio",
            "preco_oferta": "Oferta",
            "preco_tela": "Tela",
            "rating": "Rating",
            "score": "Score",
            "completude": "Completude",
            "evidencias": "Evidencias",
            "campos_com_fonte": "Campos fonte",
            "qualidade_dados": "Qualidade",
            "spread_bps": "Spread",
            "coordenador": "Coord.",
            "fonte": "Fonte",
            "codigo": "Codigo",
        }
    )
    ordem = [
        "Emissor",
        "Produto",
        "Ticker",
        "Status",
        "Idx",
        "Taxa",
        "DY",
        "P/VP",
        "Patrimonio",
        "Oferta",
        "Tela",
        "Rating",
        "Score",
        "Completude",
        "Evidencias",
        "Campos fonte",
        "Qualidade",
        "Spread",
        "Coord.",
        "Fonte",
        "Codigo",
    ]
    display = display[[c for c in ordem if c in display.columns]]

    for c in ["Score", "Spread", "DY", "P/VP", "Patrimonio", "Oferta", "Tela", "Completude"]:
        if c in display.columns:
            display[c] = _serie_numerica(display[c]).round(1)

    st.dataframe(
        display,
        width="stretch",
        hide_index=True,
        column_config={
            "Score": st.column_config.NumberColumn(format="%.1f"),
            "Spread": st.column_config.NumberColumn(format="%.0f"),
        },
    )

    st.markdown("---")
    st.subheader("Analise 360 e score")
    codigos = display["Codigo"].tolist()
    if codigos:
        cod_sel = st.selectbox("Selecione uma Oferta para Detalhar", codigos)
        if cod_sel:
            # Puxar dados detalhados via API ou DB
            init_db()
            session = SessionLocal()
            try:
                from src.db.models import ScoreLog

                o = session.query(Oferta).filter(Oferta.codigo == cod_sel).first()
                log = (
                    session.query(ScoreLog)
                    .filter(ScoreLog.oferta_id == cod_sel)
                    .order_by(ScoreLog.criado_em.desc())
                    .first()
                )
                if o:
                    st.write(
                        f"**Emissor:** {_valor_display(o.emissor)} | "
                        f"**Produto:** {_valor_display(o.produto)} | "
                        f"**Coordenador:** {_valor_display(o.coordenador)}"
                    )
                    c1, c2 = st.columns(2)
                    with c1:
                        st.write("**Score Total:**", _valor_display(o.score_atratividade))
                        st.write("**Qualidade dos Dados:**", _valor_display(o.score_confianca))
                        st.write("**Taxa:**", _valor_display(o.taxa_raw))
                        if o.produto == "fii":
                            st.write("**Ticker:**", o.ticker or "-")
                            st.write("**DY:**", f"{o.dividend_yield:.2f}%" if o.dividend_yield is not None else "-")
                            st.write("**P/VP:**", f"{o.p_vp:.2f}" if o.p_vp is not None else "-")
                            st.write(
                                "**Patrimonio:**",
                                f"R$ {o.patrimonio_mm:.1f} mi" if o.patrimonio_mm is not None else "-",
                            )
                            st.write("**Preco oferta/tela:**", f"{o.preco_oferta or '-'} / {o.preco_tela or '-'}")
                    with c2:
                        if log and log.decomposicao:
                            st.write("**Score Breakdown:**")
                            st.json(log.decomposicao)
                        else:
                            st.info("Decomposicao de score nao disponivel.")
                    evidencias = _dedup_evidencias_rows(
                        session.query(ExtracaoCampo).filter(ExtracaoCampo.oferta_id == cod_sel).all()
                    )[:20]
                    if evidencias:
                        st.write("**Evidencias:**")
                        st.dataframe(
                            pd.DataFrame(
                                [
                                    {
                                        "Campo": e.campo,
                                        "Valor": e.valor,
                                        "Pagina": e.pagina,
                                        "Confianca": e.confianca,
                                        "Status": e.status_revisao,
                                    }
                                    for e in evidencias
                                ]
                            ),
                            width="stretch",
                            hide_index=True,
                        )
                    if not evidencias:
                        st.info("📄 Nenhuma evidencia extraida — o pipeline de extracao de documentos nao processou este ativo. Execute uma coleta completa para obter evidencias.")
                    from src.analytics.recomendacao import gerar_briefing_oferta

                    briefing = gerar_briefing_oferta(
                        {**o.__dict__, "score": o.score_atratividade},
                        evidencias_count=len(evidencias),
                        score_log={"decomposicao": log.decomposicao} if log else None,
                    )
                    st.write("**Briefing executivo:**")
                    st.markdown(briefing["markdown"])
            finally:
                session.close()

with tab2:
    st.subheader("Scoreboard")
    ca, cb = st.columns(2)
    with ca:
        if not df_filtrado.empty and "score" in df_filtrado.columns:
            fig = px.histogram(
                df_filtrado.dropna(subset=["score"]),
                x="score",
                nbins=20,
                title="Distribuicao de Scores",
                color_discrete_sequence=["#38bdf8"],
                labels={"score": "Score"},
            )
            fig.update_layout(
                height=320, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#94a3b8"
            )
            st.plotly_chart(fig, width="stretch")
    with cb:
        if not df_filtrado.empty and "produto" in df_filtrado.columns:
            sp = df_filtrado.groupby("produto")["score"].mean().reset_index()
            fig2 = px.bar(
                sp,
                x="produto",
                y="score",
                title="Score por Produto",
                color="score",
                color_continuous_scale="blues",
                labels={"produto": "Produto", "score": "Medio"},
            )
            fig2.update_layout(
                height=320, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#94a3b8"
            )
            st.plotly_chart(fig2, width="stretch")
    if not df_filtrado.empty:
        st.subheader("Top 10")
        top = df_filtrado.dropna(subset=["score"]).nlargest(10, "score")[
            ["emissor", "produto", "indexador", "taxa_raw", "score", "rating", "coordenador"]
        ]
        top.columns = ["Emissor", "Produto", "Idx", "Taxa", "Score", "Rating", "Coord."]
        st.dataframe(top, width="stretch", hide_index=True)

with tab3:
    st.subheader("Curva DI vs Ofertas")
    if macro.get("curva_di"):
        curva = macro["curva_di"]
        df_curva = pd.DataFrame([{"prazo_meses": int(k), "taxa": float(v)} for k, v in curva.items()]).sort_values(
            "prazo_meses"
        )
        fig3 = go.Figure()
        fig3.add_trace(
            go.Scatter(
                x=df_curva["prazo_meses"],
                y=df_curva["taxa"],
                mode="lines+markers",
                name="Curva DI",
                line=dict(color="#f87171", width=2),
            )
        )
        fig3.update_layout(
            height=350,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_color="#94a3b8",
            xaxis_title="Prazo (meses)",
            yaxis_title="Taxa (%)",
        )
        st.plotly_chart(fig3, width="stretch")

    plot_data = df_filtrado.dropna(subset=["taxa_cdi", "score", "spread_bps"])
    if not plot_data.empty:
        st.subheader("Taxa das Ofertas vs Referencia")
        fig_offers = go.Figure()
        fig_offers.add_trace(
            go.Scatter(
                x=list(range(len(plot_data))),
                y=plot_data["taxa_cdi"],
                mode="markers",
                name="Taxa CDI",
                marker=dict(
                    size=plot_data["score"].fillna(50) / 5 + 5,
                    color=plot_data["score"].fillna(50),
                    colorscale="Viridis",
                    showscale=True,
                    colorbar_title="Score",
                ),
                text=plot_data["emissor"],
                hovertemplate="<b>%{text}</b><br>Taxa: %{y:.2f}%<br>Score: %{marker.color:.0f}<extra></extra>",
                yaxis="y",
            )
        )
        fig_offers.add_trace(
            go.Scatter(
                x=list(range(len(plot_data))),
                y=plot_data["taxa_cdi"] + plot_data["spread_bps"] / 100,
                mode="markers",
                name="Taxa + Spread",
                marker=dict(size=6, color="#fbbf24", symbol="diamond"),
                text=plot_data["emissor"],
                hovertemplate="<b>%{text}</b><br>Taxa+Spread: %{y:.2f}%<extra></extra>",
            )
        )
        fig_offers.update_layout(
            height=350,
            paper_bgcolor="rgba(0,0,0,0)",
            plot_bgcolor="rgba(0,0,0,0)",
            font_color="#94a3b8",
            xaxis_title="Oferta (indice)",
            yaxis_title="Taxa (%)",
            showlegend=True,
        )
        st.plotly_chart(fig_offers, width="stretch")

    spread_df = df_filtrado.dropna(subset=["spread_bps"])
    if not spread_df.empty:
        st.subheader("Distribuicao dos Spreads")
        fig4 = px.histogram(
            spread_df,
            x="spread_bps",
            nbins=30,
            title="",
            color_discrete_sequence=["#38bdf8"],
            labels={"spread_bps": "Spread (bps)"},
        )
        fig4.update_layout(
            height=300, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", font_color="#94a3b8"
        )
        fig4.add_vline(x=0, line_dash="dash", line_color="#f87171", annotation_text="Curva DI")
        st.plotly_chart(fig4, width="stretch")

with tab4:
    st.subheader("Comparar Ofertas")
    if not df_filtrado.empty:
        nomes = df_filtrado["emissor"].dropna().unique().tolist()
        sel = st.multiselect("Selecionar", nomes, default=nomes[:3] if len(nomes) >= 3 else nomes)
        if sel:
            comp = df_filtrado[df_filtrado["emissor"].isin(sel)]
            st.dataframe(
                comp[["emissor", "produto", "indexador", "taxa_raw", "rating", "score", "spread_bps", "coordenador"]],
                width="stretch",
                hide_index=True,
            )
            if len(comp) >= 2:
                fig5 = go.Figure()
                for _, row in comp.iterrows():
                    sc = row.get("score", 0) or 0
                    sp = min(row.get("spread_bps", 0) or 0, 200) / 2
                    rt = str(row.get("rating", ""))
                    rn = 50
                    if "AAA" in rt:
                        rn = 100
                    elif "AA" in rt:
                        rn = 85
                    elif "A" in rt:
                        rn = 70
                    elif "BBB" in rt:
                        rn = 55
                    fig5.add_trace(
                        go.Scatterpolar(
                            r=[sc, sp, rn],
                            theta=["Score", "Spread", "Rating"],
                            fill="toself",
                            name=row.get("emissor", "?"),
                        )
                    )
                fig5.update_layout(
                    polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
                    height=400,
                    paper_bgcolor="rgba(0,0,0,0)",
                    font_color="#94a3b8",
                )
                st.plotly_chart(fig5, width="stretch")

with tab5:
    st.subheader("Qualidade e Lacunas")
    sem_complementos = df_filtrado["tem_complemento"].value_counts().get(False, 0) if "tem_complemento" in df_filtrado.columns else len(df_filtrado)
    total_ofertas_tab5 = len(df_filtrado)
    kpi_sem_comp, kpi_com_comp, kpi_pct_comp, kpi_derivados, kpi_pdf = st.columns(5)
    kpi_sem_comp.metric("Sem complementos", f"{sem_complementos}")
    kpi_com_comp.metric("Com complementos", f"{total_ofertas_tab5 - sem_complementos}")
    kpi_pct_comp.metric("Cobertura", f"{(total_ofertas_tab5 - sem_complementos) / total_ofertas_tab5 * 100:.0f}%" if total_ofertas_tab5 > 0 else "-")
    kpi_derivados.metric("Derivados", _media_formatada(df_filtrado, "percentual_derivados", "{:.0f}%"))
    kpi_pdf.metric("PDFs analisados", _media_formatada(df_filtrado, "pct_pdfs_analisados", "{:.0f}%"))
    qualidade_cols = [
        "codigo",
        "produto",
        "status_ciclo",
        "emissor",
        "score",
        "completude",
        "evidencias",
        "docs_total",
        "pdfs_analisados",
        "pdfs_uteis",
        "campos_com_fonte",
        "tem_complemento",
        "percentual_areas_completas",
        "percentual_observados",
        "percentual_derivados",
        "percentual_indisponiveis",
        "areas_vazias",
        "qualidade_dados",
        "taxa_observada",
    ]
    qualidade_cols = [c for c in qualidade_cols if c in df_filtrado.columns]
    qualidade = df_filtrado[qualidade_cols].copy().sort_values(["completude", "evidencias"], ascending=[True, True])
    qualidade = qualidade.rename(
        columns={
            "codigo": "Codigo",
            "produto": "Produto",
            "status_ciclo": "Status",
            "emissor": "Emissor",
            "score": "Score",
            "completude": "Completude",
            "evidencias": "Evidencias",
            "docs_total": "Docs",
            "pdfs_analisados": "PDFs analisados",
            "pdfs_uteis": "PDFs uteis",
            "campos_com_fonte": "Campos com fonte",
            "tem_complemento": "Complemento",
            "percentual_areas_completas": "Areas completas",
            "percentual_observados": "% observados",
            "percentual_derivados": "% derivados",
            "percentual_indisponiveis": "% indisponiveis",
            "areas_vazias": "Areas vazias",
            "qualidade_dados": "Qualidade",
            "taxa_observada": "Taxa observada",
        }
    )
    st.dataframe(qualidade, width="stretch", hide_index=True)

    fontes_counter = Counter()
    for fontes in df_filtrado.get("fontes_indicadores_fii", []):
        if isinstance(fontes, dict):
            for fonte_nome in fontes.values():
                if isinstance(fonte_nome, str):
                    fontes_counter[fonte_nome] += 1
    if fontes_counter:
        st.subheader("Fontes dos indicadores FII")
        st.dataframe(
            pd.DataFrame(
                [{"Fonte": fonte, "Campos preenchidos": total} for fonte, total in fontes_counter.most_common()]
            ),
            width="stretch",
            hide_index=True,
        )

    gap_rows = []
    for _, row in df_filtrado.iterrows():
        campos = _campos_esperados(row.get("produto", ""))
        faltantes = [campo for campo in campos if not _valor_preenchido(row.get(campo))]
        for campo in faltantes:
            gap_rows.append({"Campo": campo, "Produto": row.get("produto", ""), "Codigo": row.get("codigo", "")})
    if gap_rows:
        gaps = pd.DataFrame(gap_rows)
        resumo = gaps.groupby(["Produto", "Campo"]).size().reset_index(name="Ofertas com lacuna")
        st.subheader("Campos que mais bloqueiam decisao")
        st.dataframe(resumo.sort_values("Ofertas com lacuna", ascending=False), width="stretch", hide_index=True)

    codigos_qualidade = df_filtrado["codigo"].dropna().tolist()
    if codigos_qualidade:
        st.subheader("Fonte por campo")
        cod_qualidade = st.selectbox("Oferta", codigos_qualidade, key="qualidade_oferta")
        row = df_filtrado[df_filtrado["codigo"] == cod_qualidade].iloc[0]
        fontes = row.get("fontes_indicadores_fii") if isinstance(row.get("fontes_indicadores_fii"), dict) else {}
        campo_fontes = row.get("campo_fontes") if isinstance(row.get("campo_fontes"), dict) else {}
        derivados = row.get("derivados") if isinstance(row.get("derivados"), dict) else {}
        campos = _campos_esperados(row.get("produto", ""))
        detalhe = []
        for campo in campos:
            valor = row.get(campo)
            preenchido = _valor_preenchido(valor)
            fonte_campo = campo_fontes.get(campo) if isinstance(campo_fontes.get(campo), dict) else {}
            derivado = derivados.get(campo) if isinstance(derivados.get(campo), dict) else {}
            detalhe.append(
                {
                    "Campo": campo,
                    "Valor": _valor_display(valor if preenchido else derivado.get("valor")),
                    "Fonte": fontes.get(campo) or fonte_campo.get("fonte") or ("calculo_derivado" if derivado else "oferta/documento" if preenchido else "-"),
                    "Documento": fonte_campo.get("documento_id", "-") if fonte_campo else "-",
                    "Status": "derivado" if derivado else "preenchido" if preenchido else "lacuna",
                    "Formula": derivado.get("formula", "-") if derivado else "-",
                    "Insumos": _valor_display(derivado.get("insumos")) if derivado else "-",
                    "Motivo lacuna": "-" if preenchido else _motivo_lacuna(row, campo),
                }
            )
        st.dataframe(pd.DataFrame(detalhe), width="stretch", hide_index=True)

        complementos_data = row.get("complementos") if isinstance(row.get("complementos"), dict) else {}
        areas_comp = complementos_data.get("areas", {}) if isinstance(complementos_data.get("areas"), dict) else {}
        campos_comp = complementos_data.get("campos", {}) if isinstance(complementos_data.get("campos"), dict) else {}
        if not areas_comp and not campos_comp and not row.get("tem_complemento"):
            st.warning(
                "🔧 Complementos nao gerados para esta oferta. "
                "Eles categorizam cada campo por area (identificacao, produto, risco etc.) "
                "e status (observado, conectado, inferido, indisponivel)."
            )
            if st.button("Gerar complementos agora", key=f"gen_comp_{cod_qualidade}", use_container_width=True):
                init_db()
                s = SessionLocal()
                try:
                    from src.analytics.complementos import gerar_complementos_universais
                    from src.db.models import MacroDiaria

                    o_db = s.query(Oferta).filter(Oferta.codigo == cod_qualidade).first()
                    todas = s.query(Oferta).all()
                    macro_row = s.query(MacroDiaria).order_by(MacroDiaria.data.desc()).first()
                    macro_dict = {
                        "selic_atual": macro_row.selic_atual, "selic_proxima": macro_row.selic_proxima,
                        "ipca_12m": macro_row.ipca_12m, "ipca_proximo_12m": macro_row.ipca_proximo_12m,
                        "igpm_12m": macro_row.igpm_12m, "regime_mercado": macro_row.regime_mercado,
                        "curva_di": macro_row.curva_di,
                    } if macro_row else {}
                    gerar_complementos_universais(todas, macro_dict)
                    s.commit()
                    st.success("Complementos gerados! Atualizando...")
                    st.cache_data.clear()
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro ao gerar complementos: {e}")
                finally:
                    s.close()
        elif areas_comp:
            total_observados = sum(
                1 for area in areas_comp.values()
                if isinstance(area, dict)
                for c in (area.get("campos", {}) or {}).values()
                if isinstance(c, dict) and c.get("observed")
            )
            if total_observados == 0:
                st.warning(
                    "⚠️ Esta oferta tem complementos gerados, mas nenhum campo foi observado diretamente "
                    "nas fontes disponiveis. Os dados abaixo sao inferidos contextualmente. "
                    "Execute uma coleta completa para obter dados reais."
                )
            st.subheader("Areas de complementos")
            area_rows = []
            comp_rows = []
            for area_nome, area in areas_comp.items():
                if not isinstance(area, dict):
                    continue
                campos_area = area.get("campos", {}) if isinstance(area.get("campos"), dict) else {}
                status_area = Counter(
                    info.get("status", "-") for info in campos_area.values() if isinstance(info, dict)
                )
                area_rows.append(
                    {
                        "Area": area_nome,
                        "Status": area.get("status", "-"),
                        "Campos": len(campos_area),
                        "Observados": area.get("observados", 0),
                        "Nao observados": area.get("nao_observados", 0),
                        "Distribuicao": dict(status_area),
                    }
                )
                for campo, info in campos_area.items():
                    if not isinstance(info, dict):
                        continue
                    comp_rows.append(
                        {
                            "Area": area_nome,
                            "Campo": campo,
                            "Valor": _valor_display(info.get("valor")),
                            "Status": info.get("status", "-"),
                            "Fonte": info.get("fonte", "-"),
                            "Confianca": info.get("match_confidence", "-"),
                            "Observado": info.get("observed", False),
                            "Formula": info.get("formula", "-"),
                            "Insumos": _valor_display(info.get("insumos", "")),
                            "Motivo": info.get("motivo", "-"),
                        }
                    )
            st.dataframe(pd.DataFrame(area_rows), width="stretch", hide_index=True)
            st.subheader("Complementos observados/conectados/inferidos")
            st.dataframe(pd.DataFrame(comp_rows), width="stretch", hide_index=True)
            derivados_row = row.get("derivados") if isinstance(row.get("derivados"), dict) else {}
            if derivados_row:
                st.subheader("Campos derivados auditaveis")
                st.dataframe(
                    pd.DataFrame(
                        [
                            {
                                "Campo": campo,
                                "Valor": _valor_display(info.get("valor")),
                                "Formula": info.get("formula", "-"),
                                "Insumos": _valor_display(info.get("insumos", "")),
                                "Fontes dos insumos": _valor_display(info.get("fontes_insumos", "")),
                                "Confianca": info.get("derivation_confidence", "-"),
                            }
                            for campo, info in derivados_row.items()
                            if isinstance(info, dict)
                        ]
                    ),
                    width="stretch",
                    hide_index=True,
                )
            conflitos = row.get("conflitos_derivados") if isinstance(row.get("conflitos_derivados"), list) else []
            if conflitos:
                st.subheader("Conflitos observado vs derivado")
                st.dataframe(pd.DataFrame(conflitos), width="stretch", hide_index=True)
        elif campos_comp:
            st.subheader("Complementos observados/conectados/inferidos")
            comp_rows = []
            for campo, info in campos_comp.items():
                if not isinstance(info, dict):
                    continue
                comp_rows.append(
                    {
                        "Campo": campo,
                        "Valor": _valor_display(info.get("valor")),
                    "Status": info.get("status", "-"),
                    "Fonte": info.get("fonte", "-"),
                    "Confianca": info.get("match_confidence", "-"),
                    "Observado": info.get("observed", False),
                    "Formula": info.get("formula", "-"),
                    "Insumos": _valor_display(info.get("insumos", "")),
                }
                )
            st.dataframe(pd.DataFrame(comp_rows), width="stretch", hide_index=True)

        init_db()
        s_docs = SessionLocal()
        try:
            docs = s_docs.query(Documento).filter(Documento.oferta_id == cod_qualidade).all()
            if docs:
                st.subheader("Documentos analisados")
                doc_rows = []
                for doc in docs:
                    meta_doc = doc.metadata_json if isinstance(doc.metadata_json, dict) else {}
                    inv = meta_doc.get("inventario_documental") or {}
                    doc_rows.append(
                        {
                            "Documento": doc.nome_arquivo or doc.id,
                            "Tipo": inv.get("tipo") or meta_doc.get("tipo_documento_classificado") or doc.tipo,
                            "Status": inv.get("status_extracao") or meta_doc.get("status_extracao") or "-",
                            "Motivo": inv.get("motivo") or meta_doc.get("motivo_extracao") or "-",
                            "Paginas": inv.get("paginas_total", "-"),
                            "Paginas usadas": _valor_display(inv.get("paginas_relevantes", [])),
                            "Campos": _valor_display(inv.get("campos_extraidos", [])),
                            "Fonte": doc.fonte,
                        }
                    )
                st.dataframe(pd.DataFrame(doc_rows), width="stretch", hide_index=True)
        finally:
            s_docs.close()

with tab6:
    st.subheader("Assistente")
    if "messages" not in st.session_state:
        st.session_state.messages = []
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
    if prompt := st.chat_input('Pergunte (ex: "melhores ofertas hoje?")'):
        st.session_state.messages.append({"role": "user", "content": prompt})
        with st.chat_message("user"):
            st.markdown(prompt)
        with st.chat_message("assistant"):
            try:
                from src.agents.reagente import build_agent
                from src.vectorstore.graphrag import get_graphrag

                q = prompt.lower()
                resp = ""
                place = st.empty()
                if any(
                    p in q for p in ["emissor", "coordenador", "rating", "mercado", "debenture", "cri", "cra", "cdb"]
                ):
                    resp = get_graphrag().graph_query(prompt)
                    place.markdown(resp)
                if not resp:
                    agent = build_agent()
                    for step in agent.stream(
                        {"messages": [{"role": "user", "content": prompt}]}, 
                        {"configurable": {"thread_id": "streamlit_chat"}},
                        stream_mode="updates"
                    ):
                        if "agent" in step:
                            last = step["agent"]["messages"][-1]
                            if last.content:
                                resp += last.content
                                place.markdown(resp + "...")
                if not resp:
                    resp = "Nao encontrei informacoes para sua pergunta."
                place.markdown(resp)
                st.session_state.messages.append({"role": "assistant", "content": resp})
            except Exception as e:
                st.error(f"Erro: {e}")

st.markdown("---")
st.caption("BTG Intelligence v0.6.0 - Dados reais: CVM, B3, BCB, ANBIMA quando disponivel e plataformas publicas")
