# BTG Intelligence — Pipeline

## Fluxo de Execução

O pipeline orquestra 9 nodes em sequência via LangGraph StateGraph:

```
coletar → extrair → persistir → analisar → persistir_scores → graphrag → detectar → alertar → sintetizar
```

### 1. Coletar (`node_coletar`)

Executa todos os coletores em paralelo via `asyncio.gather`:

| Coletor | Fonte | Dados |
|---------|-------|-------|
| ANBIMA | API OAuth2 | Debêntures, CRI, CRA, FII, curvas |
| CVM | Dados Abertos | Prospectos, avisos, documentos |
| BCB | SGS + Focus | SELIC, IPCA, PTAX, IGPM, curva DI |
| Plataformas | Playwright | XP, BTG, Genial (API + HTML fallback) |
| Securitizadoras | HTTP | True, Opea, Habitasec |
| RI | HTTP | Petrobras, Vale, Bradesco, Itaú... |
| WhatsApp | Webhook | Ofertas via mensagem |

**Calendário B3:** Se o dia não for útil (feriado ou fim de semana),
a coleta é pulada.

**Horário recomendado:** Pipeline deve rodar após 20h (ANBIMA publica
dados diários às 20h) e antes das 6:45 (mesa de distribuição começa).

### 2. Extrair (`node_extrair_documentos`)

Extrai campos estruturados de prospectos PDF usando Groq Llama 4 Scout.

**Estratégia:**
- Foca na Seção "Principais Características da Oferta" (max 15 páginas)
- Schema reduzido de 14 campos essenciais
- Se confidence < 0.5 → re-extração com modo detalhado (reflection loop)
- Máximo 2 tentativas por documento

### 3. Persistir (`node_persistir`)

Salva dados brutos (RawOffer, RawDocument) e macro no SQLite via
SQLAlchemy `session.merge()` (upsert por codigo/ISIN).

### 4. Analisar (`node_analisar`)

Para cada oferta:
1. **Normalizar taxa**: CDI+spread, IPCA+spread, PRE (via `normalizacao.py`)
2. **Calcular spread** vs curva ANBIMA
3. **Gross-up IR** conforme tabela regressiva
4. **Calcular score** com 7 dimensões:

| Dimensão | Peso | Fonte |
|----------|:----:|-------|
| Prêmio da Curva | 30% | spread_bps |
| Rating | 20% | AAA→100, D→0 |
| Garantia | 15% | real→100, quirografária→30 |
| Liquidez | 10% | CDB=80, FIP=30 |
| Timing | 10% | SELIC vs IPCA, regime |
| Origem | 10% | BTG=100, XP=95... |
| Complexidade | 5% | erros na extração |

5. **Clusterizar** ofertas via DBSCAN (features: spread, prazo, volume, rating)

### 5. Persistir Scores (`node_persistir_scores`)

Salva score + decomposição no `ScoreLog` e atualiza `Oferta` com
score total, spread, cluster.

### 6. GraphRAG Index (`node_graphrag_index`)

1. Indexa ofertas no **Qdrant** (embeddings Serafim 900m)
2. Carrega **GraphRAG** em memória (grafo emissor↔coordenador↔oferta)

### 7. Detectar Pré-Publica (`node_detectar_pre_publica`)

Varre sites de securitizadoras (True, Opea, Habitasec) e RI de empresas
em busca de ofertas antes da distribuição massificada.

### 8. Alertar (`node_alertar`)

Dispara alertas via canais configurados (Telegram/WhatsApp/Slack)
para ofertas com score >= 65 (configurável).

### 9. Sintetizar (`node_sintetizar`)

Gera resumo textual da execução: ofertas analisadas, breakdown,
score médio, extrações, erros.

## Loop Reflexivo

Se `avaliar_completeza()` retornar < 0.4 ou menos de 2 campos essenciais
preenchidos, o `reflexivo.py` re-executa a extração com `modo_detalhado=True`
(prompt mais específico, pedindo campos um a um). Máximo 2 tentativas.

## ML Drift Monitoring

Semanalmente, `drift_monitor.py` calcula PSI (Population Stability Index)
nas features de spread e score:

- PSI < 0.10: estável
- PSI 0.10-0.25: alerta
- PSI > 0.25: crítico → recomenda retreino
