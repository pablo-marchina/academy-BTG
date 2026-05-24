from __future__ import annotations
import asyncio
from typing import Any, Dict

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.config import settings
from src.db.engine import SessionLocal, init_db
from src.db.models import ExtracaoCampo, MacroDiaria, Oferta

_MAP_PRODUTO = {
    "debÃªnture": "debenture", "debentures": "debenture", "debÃªntures": "debenture",
    "certificados de recebÃ­veis imobiliÃ¡rios": "cri",
    "certificados de recebÃ­veis do agronegÃ³cio": "cra",
    "recebÃ­veis imobiliÃ¡rios": "cri",
    "recebÃ­veis do agronegÃ³cio": "cra",
    "recebiveis imobiliarios": "cri",
    "recebiveis do agronegocio": "cra",
    "cotas de fii": "fii", "cotas de fip": "fip", "cotas de fiagro": "fiagro",
    "cotas de fidc": "fidc", "cotas de fif": "fif",
    "cotas de fundos de infra": "fundos_de_infra",
    "notas comerciais": "nota_comercial", "nota comercial": "nota_comercial",
    "cÃ©dula de produto rural financeira": "cpr_financeira",
    "outros tÃ­tulos de securitizaÃ§Ã£o": "securitizacao",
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
            "ticker", "emissor", "status_ciclo", "segmento_fii", "gestor", "patrimonio_mm",
            "dividend_yield", "p_vp", "preco_oferta", "preco_tela",
            "liquidez_diaria_mm", "score",
        ]
    return [
        "emissor", "produto", "status_ciclo", "indexador", "taxa_raw", "spread_bps",
        "vencimento", "rating", "coordenador", "volume_mm", "score",
    ]


def _completude(row: dict) -> float:
    esperados = _campos_esperados(row.get("produto", ""))
    presentes = sum(1 for campo in esperados if row.get(campo) not in (None, "", [], {}))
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


@st.cache_data(ttl=300)
def carregar_ofertas(limite: int = 500) -> pd.DataFrame:
    init_db()
    session = SessionLocal()
    try:
        rows = session.query(Oferta).order_by(Oferta.score_atratividade.desc().nullslast()).limit(limite).all()
        data = []
        for r in rows:
            data.append({
                "id": r.id, "codigo": r.codigo, "fonte": r.fonte,
                "produto": _normalizar_produto(r.produto), "emissor": r.emissor, "indexador": r.indexador,
                "taxa_raw": r.taxa_raw, "vencimento": r.vencimento, "rating": r.rating,
                "coordenador": r.coordenador, "volume_mm": r.volume_mm,
                "status_ciclo": getattr(r, "status_ciclo", None),
                "score": r.score_atratividade, "score_confianca": r.score_confianca,
                "spread_bps": r.spread_curva_bps, "taxa_cdi": r.taxa_cdi,
                "taxa_ipca": r.taxa_ipca, "cluster": r.cluster_peers,
                "taxa_observada": bool(r.taxa_raw),
                "qualidade_dados": (
                    "baixa" if not r.taxa_raw or (r.score_confianca is not None and r.score_confianca < 0.55)
                    else "media" if r.score_confianca is not None and r.score_confianca < 0.8
                    else "alta"
                ),
                "is_taxa_estimada": getattr(r, 'is_taxa_estimada', False),
                "is_rating_estimado": getattr(r, 'is_rating_estimado', False),
                "ticker": getattr(r, "ticker", None),
                "segmento_fii": getattr(r, "segmento_fii", None),
                "dividend_yield": getattr(r, "dividend_yield", None),
                "p_vp": getattr(r, "p_vp", None),
                "patrimonio_mm": getattr(r, "patrimonio_mm", None),
                "preco_oferta": getattr(r, "preco_oferta", None),
                "preco_tela": getattr(r, "preco_tela", None),
                "liquidez_diaria_mm": getattr(r, "liquidez_diaria_mm", None),
                "desconto_premio_tela_pct": getattr(r, "desconto_premio_tela_pct", None),
            })
            evidencias = _dedup_evidencias_rows(session.query(ExtracaoCampo).filter(ExtracaoCampo.oferta_id == r.codigo).all())
            data[-1]["evidencias"] = len(evidencias)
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
            return {"data": row.data.isoformat() if row.data else "", "selic_atual": row.selic_atual,
                    "selic_proxima": row.selic_proxima, "ipca_12m": row.ipca_12m,
                    "ipca_proximo_12m": row.ipca_proximo_12m, "igpm_12m": row.igpm_12m,
                    "regime_mercado": row.regime_mercado, "curva_di": row.curva_di}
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
    col1.metric("SELIC", f"{selic:.2f}%" if selic else "-", delta_color="inverse")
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
    score_min = st.slider("Score mÃ­n.", 0, 100, 0)
    if st.button("ðŸ”„ Coletar", width='stretch'):
        with st.spinner("Pipeline em execuÃ§Ã£o..."):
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

kpi1, kpi2, kpi3, kpi4, kpi5, kpi6 = st.columns(6)
kpi1.metric("Ofertas", f"{len(df_filtrado)}", f"{len(df_filtrado) - len(df)} vs total" if len(df) > 0 else None)
kpi2.metric("Score MÃ©dio", f"{df_filtrado['score'].mean():.1f}" if not df_filtrado.empty and "score" in df_filtrado.columns else "-")
kpi3.metric("Spread MÃ©dio", f"{df_filtrado['spread_bps'].mean():.0f} bps" if not df_filtrado.empty and "spread_bps" in df_filtrado.columns else "-")
kpi4.metric("Top Rating", df_filtrado["rating"].dropna().min() if not df_filtrado.empty and df_filtrado["rating"].dropna().shape[0] > 0 else "-")
kpi5.metric("Produtos", f"{df_filtrado['produto'].nunique()}" if not df_filtrado.empty and "produto" in df_filtrado.columns else "-")
kpi6.metric("Completude", f"{df_filtrado['completude'].mean() * 100:.0f}%" if not df_filtrado.empty and "completude" in df_filtrado.columns else "-")

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs(["ðŸ“‹ Cockpit (Ofertas)", "ðŸŽ¯ Scoreboard", "ðŸ“ˆ Curva", "ðŸ”¬ Comparar", "ðŸ§¾ Qualidade", "ðŸ’¬ Chat"])

with tab1:
    st.subheader(f"Cockpit - Ofertas ({len(df_filtrado)})")
    cols = ["emissor", "produto", "ticker", "status_ciclo", "indexador", "taxa_raw", "is_taxa_estimada", "dividend_yield", "p_vp", "preco_oferta", "preco_tela", "rating", "score", "completude", "evidencias", "qualidade_dados", "spread_bps", "coordenador", "fonte", "codigo"]
    cols = [c for c in cols if c in df_filtrado.columns]
    display = df_filtrado[cols].copy()
    display["Taxa"] = display.apply(lambda x: f"{x['taxa_raw']} âš ï¸ (Est)" if x.get('is_taxa_estimada') else x['taxa_raw'], axis=1)
    display = display.drop(columns=["taxa_raw", "is_taxa_estimada"])
    display = display.rename(columns={
        "emissor": "Emissor", "produto": "Produto", "ticker": "Ticker", "status_ciclo": "Status", "indexador": "Idx",
        "dividend_yield": "DY", "p_vp": "P/VP", "preco_oferta": "Oferta", "preco_tela": "Tela",
        "rating": "Rating", "score": "Score", "completude": "Completude", "evidencias": "Evidencias", "qualidade_dados": "Qualidade", "spread_bps": "Spread",
        "coordenador": "Coord.", "fonte": "Fonte", "codigo": "Codigo",
    })
    ordem = ["Emissor", "Produto", "Ticker", "Status", "Idx", "Taxa", "DY", "P/VP", "Oferta", "Tela", "Rating", "Score", "Completude", "Evidencias", "Qualidade", "Spread", "Coord.", "Fonte", "Codigo"]
    display = display[[c for c in ordem if c in display.columns]]

    for c in ["Score", "Spread", "DY", "P/VP", "Oferta", "Tela", "Completude"]:
        if c in display.columns:
            display[c] = display[c].round(1)

    st.dataframe(display, width='stretch', hide_index=True,
                 column_config={"Score": st.column_config.NumberColumn(format="%.1f"),
                                "Spread": st.column_config.NumberColumn(format="%.0f")})

    st.markdown("---")
    st.subheader("AnÃ¡lise 360 e Score Breakdown")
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
                log = session.query(ScoreLog).filter(ScoreLog.oferta_id == cod_sel).order_by(ScoreLog.criado_em.desc()).first()
                if o:
                    st.write(f"**Emissor:** {o.emissor} | **Produto:** {o.produto} | **Coordenador:** {o.coordenador}")
                    c1, c2 = st.columns(2)
                    with c1:
                        st.write("**Score Total:**", o.score_atratividade)
                        st.write("**Qualidade dos Dados:**", o.score_confianca)
                        st.write("**Taxa:**", o.taxa_raw)
                        if o.produto == "fii":
                            st.write("**Ticker:**", o.ticker or "-")
                            st.write("**DY:**", f"{o.dividend_yield:.2f}%" if o.dividend_yield is not None else "-")
                            st.write("**P/VP:**", f"{o.p_vp:.2f}" if o.p_vp is not None else "-")
                            st.write("**PreÃ§o oferta/tela:**", f"{o.preco_oferta or '-'} / {o.preco_tela or '-'}")
                        if getattr(o, 'is_taxa_estimada', False):
                            st.warning("âš ï¸ AtenÃ§Ã£o: A taxa desta oferta foi estimada/inferida e nÃ£o confirmada na fonte.")
                    with c2:
                        if log and log.decomposicao:
                            st.write("**Score Breakdown:**")
                            st.json(log.decomposicao)
                        else:
                            st.info("DecomposiÃ§Ã£o de score nÃ£o disponÃ­vel.")
                    evidencias = _dedup_evidencias_rows(session.query(ExtracaoCampo).filter(ExtracaoCampo.oferta_id == cod_sel).all())[:20]
                    if evidencias:
                        st.write("**EvidÃªncias:**")
                        st.dataframe(pd.DataFrame([{
                            "Campo": e.campo,
                            "Valor": e.valor,
                            "Pagina": e.pagina,
                            "Confianca": e.confianca,
                            "Status": e.status_revisao,
                        } for e in evidencias]), width='stretch', hide_index=True)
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
            fig = px.histogram(df_filtrado.dropna(subset=["score"]), x="score", nbins=20,
                               title="DistribuiÃ§Ã£o de Scores", color_discrete_sequence=["#38bdf8"],
                               labels={"score": "Score"})
            fig.update_layout(height=320, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                              font_color="#94a3b8")
            st.plotly_chart(fig, width='stretch')
    with cb:
        if not df_filtrado.empty and "produto" in df_filtrado.columns:
            sp = df_filtrado.groupby("produto")["score"].mean().reset_index()
            fig2 = px.bar(sp, x="produto", y="score", title="Score por Produto",
                          color="score", color_continuous_scale="blues",
                          labels={"produto": "Produto", "score": "MÃ©dio"})
            fig2.update_layout(height=320, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                               font_color="#94a3b8")
            st.plotly_chart(fig2, width='stretch')
    if not df_filtrado.empty:
        st.subheader("Top 10")
        top = df_filtrado.dropna(subset=["score"]).nlargest(10, "score")[
            ["emissor", "produto", "indexador", "taxa_raw", "score", "rating", "coordenador"]
        ]
        top.columns = ["Emissor", "Produto", "Idx", "Taxa", "Score", "Rating", "Coord."]
        st.dataframe(top, width='stretch', hide_index=True)

with tab3:
    st.subheader("Curva DI vs Ofertas")
    if macro.get("curva_di"):
        curva = macro["curva_di"]
        df_curva = pd.DataFrame([{"prazo_meses": int(k), "taxa": float(v)} for k, v in curva.items()]).sort_values("prazo_meses")
        fig3 = go.Figure()
        fig3.add_trace(go.Scatter(x=df_curva["prazo_meses"], y=df_curva["taxa"],
                                   mode="lines+markers", name="Curva DI",
                                   line=dict(color="#f87171", width=2)))
        fig3.update_layout(height=350, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                           font_color="#94a3b8", xaxis_title="Prazo (meses)", yaxis_title="Taxa (%)")
        st.plotly_chart(fig3, width='stretch')

    plot_data = df_filtrado.dropna(subset=["taxa_cdi", "score", "spread_bps"])
    if not plot_data.empty:
        st.subheader("Taxa das Ofertas vs ReferÃªncia")
        fig_offers = go.Figure()
        fig_offers.add_trace(go.Scatter(
            x=list(range(len(plot_data))),
            y=plot_data["taxa_cdi"],
            mode="markers",
            name="Taxa CDI",
            marker=dict(size=plot_data["score"].fillna(50) / 5 + 5,
                        color=plot_data["score"].fillna(50),
                        colorscale="Viridis", showscale=True, colorbar_title="Score"),
            text=plot_data["emissor"],
            hovertemplate="<b>%{text}</b><br>Taxa: %{y:.2f}%<br>Score: %{marker.color:.0f}<extra></extra>",
            yaxis="y",
        ))
        fig_offers.add_trace(go.Scatter(
            x=list(range(len(plot_data))),
            y=plot_data["taxa_cdi"] + plot_data["spread_bps"] / 100,
            mode="markers",
            name="Taxa + Spread",
            marker=dict(size=6, color="#fbbf24", symbol="diamond"),
            text=plot_data["emissor"],
            hovertemplate="<b>%{text}</b><br>Taxa+Spread: %{y:.2f}%<extra></extra>",
        ))
        fig_offers.update_layout(height=350, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                                 font_color="#94a3b8", xaxis_title="Oferta (Ã­ndice)", yaxis_title="Taxa (%)",
                                 showlegend=True)
        st.plotly_chart(fig_offers, width='stretch')

    spread_df = df_filtrado.dropna(subset=["spread_bps"])
    if not spread_df.empty:
        st.subheader("DistribuiÃ§Ã£o dos Spreads")
        fig4 = px.histogram(spread_df, x="spread_bps", nbins=30, title="",
                            color_discrete_sequence=["#38bdf8"],
                            labels={"spread_bps": "Spread (bps)"})
        fig4.update_layout(height=300, paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                           font_color="#94a3b8")
        fig4.add_vline(x=0, line_dash="dash", line_color="#f87171", annotation_text="Curva DI")
        st.plotly_chart(fig4, width='stretch')

with tab4:
    st.subheader("Comparar Ofertas")
    if not df_filtrado.empty:
        nomes = df_filtrado["emissor"].dropna().unique().tolist()
        sel = st.multiselect("Selecionar", nomes, default=nomes[:3] if len(nomes) >= 3 else nomes)
        if sel:
            comp = df_filtrado[df_filtrado["emissor"].isin(sel)]
            st.dataframe(comp[["emissor", "produto", "indexador", "taxa_raw", "rating", "score", "spread_bps", "coordenador"]],
                         width='stretch', hide_index=True)
            if len(comp) >= 2:
                fig5 = go.Figure()
                for _, row in comp.iterrows():
                    sc = row.get("score", 0) or 0
                    sp = min(row.get("spread_bps", 0) or 0, 200) / 2
                    rt = str(row.get("rating", ""))
                    rn = 50
                    if "AAA" in rt: rn = 100
                    elif "AA" in rt: rn = 85
                    elif "A" in rt: rn = 70
                    elif "BBB" in rt: rn = 55
                    fig5.add_trace(go.Scatterpolar(r=[sc, sp, rn],
                                                    theta=["Score", "Spread", "Rating"],
                                                    fill="toself", name=row.get("emissor", "?")))
                fig5.update_layout(polar=dict(radialaxis=dict(visible=True, range=[0, 100])),
                                   height=400, paper_bgcolor="rgba(0,0,0,0)", font_color="#94a3b8")
                st.plotly_chart(fig5, width='stretch')

with tab5:
    st.subheader("Qualidade e Lacunas")
    qualidade_cols = ["codigo", "produto", "status_ciclo", "emissor", "score", "completude", "evidencias", "qualidade_dados", "taxa_observada"]
    qualidade_cols = [c for c in qualidade_cols if c in df_filtrado.columns]
    qualidade = df_filtrado[qualidade_cols].copy().sort_values(["completude", "evidencias"], ascending=[True, True])
    qualidade = qualidade.rename(columns={
        "codigo": "Codigo",
        "produto": "Produto",
        "status_ciclo": "Status",
        "emissor": "Emissor",
        "score": "Score",
        "completude": "Completude",
        "evidencias": "Evidencias",
        "qualidade_dados": "Qualidade",
        "taxa_observada": "Taxa observada",
    })
    st.dataframe(qualidade, width='stretch', hide_index=True)

    gap_rows = []
    for _, row in df_filtrado.iterrows():
        campos = _campos_esperados(row.get("produto", ""))
        faltantes = [campo for campo in campos if row.get(campo) in (None, "", [], {})]
        for campo in faltantes:
            gap_rows.append({"Campo": campo, "Produto": row.get("produto", ""), "Codigo": row.get("codigo", "")})
    if gap_rows:
        gaps = pd.DataFrame(gap_rows)
        resumo = gaps.groupby(["Produto", "Campo"]).size().reset_index(name="Ofertas com lacuna")
        st.subheader("Campos que mais bloqueiam decisÃ£o")
        st.dataframe(resumo.sort_values("Ofertas com lacuna", ascending=False), width='stretch', hide_index=True)

with tab6:
    st.subheader("Assistente")
    if "messages" not in st.session_state:
        st.session_state.messages = []
    for msg in st.session_state.messages:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])
    if prompt := st.chat_input('Pergunte (ex: \"melhores ofertas hoje?\")'):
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
                if any(p in q for p in ["emissor", "coordenador", "rating", "mercado", "debenture", "cri", "cra", "cdb"]):
                    resp = get_graphrag().graph_query(prompt)
                    place.markdown(resp)
                if not resp:
                    agent = build_agent()
                    for step in agent.stream({"messages": [{"role": "user", "content": prompt}]}, stream_mode="updates"):
                        if "agent" in step:
                            last = step["agent"]["messages"][-1]
                            if last.content:
                                resp += last.content
                                place.markdown(resp + "â–Œ")
                if not resp:
                    resp = "NÃ£o encontrei informaÃ§Ãµes para sua pergunta."
                place.markdown(resp)
                st.session_state.messages.append({"role": "assistant", "content": resp})
            except Exception as e:
                st.error(f"Erro: {e}")

st.markdown("---")
st.caption("BTG Intelligence v0.6.0 â€” Dados: ANBIMA, CVM, BCB, Plataformas")
