# Analytics Detalhado - BTG Intelligence

## XAI Waterfall (`xai_explainer.py`)

Decomposicao grafica da taxa de uma oferta em componentes:
- **Taxa base**: CDI, IPCA ou PRE
- **Premio por rating**: adicional por risco de credito
- **Premio por prazo**: adicional por duration
- **Premio por garantia**: desconto para ofertas com garantia real
- **Premio por liquidez**: ajuste por volume de emissao
- **Taxa final**: soma de todos os componentes

Endpoint: `GET /offer/{codigo}/xai`
Frontend: Componente `XAIWaterfall` no Raio-X 360

## Deteccao de Anomalias v1 (`anomalies.py`)
Metodo estatistico basico usando z-score para detectar ofertas com taxas ou spreads fora da media do peer group.

## Deteccao de Anomalias v2 (`anomalies_v2.py`)
Criterios avancados:
- Spread muito acima ou abaixo da media do produto
- Prazo atipico para o tipo de produto
- Rating inconsistente com o spread
- Volume muito acima do esperado
- Score muito baixo para o perfil da oferta

## Matching por Perfil (`matching.py`)
Corresponde ofertas ao perfil do investidor:
- **Conservador**: prefere rating alto (AA+ ou superior), prazo curto (<36m), garantia real
- **Moderado**: aceita rating medio (A- ou superior), prazo medio (12-60m)
- **Agressivo**: busca maior retorno, aceita rating inferior, prazo maior

## Inteligencia Competitiva (`competitive_intel.py`)
Analise de mercado por coordenador:
- **Coverage**: cobertura de ofertas por fonte/coordenador
- **Gaps**: ofertas que o BTG nao cobre mas concorrentes sim
- **Share**: market share por tipo de produto
- **Pricing**: spread medio por fonte e produto

## Monitoramento de Drift (`drift_monitor.py`)
Population Stability Index (PSI) para detectar mudancas na distribuicao de scores e spreads ao longo do tempo. PSI > 0.25 indica mudanca significativa.

## Normalizacao (`normalizacao.py`)
Converte taxas para base CDI, IPCA ou PRE. Calcula spread vs curva DI ANBIMA.

## Campos Derivados (`derivados.py`)
Calcula automaticamente: prazo em meses, spread em bps, taxa liquida de IR, premio sobre curva.

## Complementos (`complementos.py`)
Preenche campos faltantes usando fontes alternativas e heuristicas. Gera metadados auditaveis.

## Consolidacao (`consolidacao.py`)
Deduplica ofertas mesmo codigo/ISIN de fontes diferentes, priorizando fontes oficiais (CVM > ANBIMA > Plataforma).

## Ciclo de Vida (`ciclo.py`)
Infere o status do ciclo de vida de uma oferta com base em datas:
- `nova` — data de inicio futura
- `em_reserva` — dentro do periodo de reserva
- `encerrada` — fim da reserva passado
- `liquidada` — liquidacao ocorrida
- `sem_cronograma` — sem dados suficientes

Integrado ao pipeline: `status_ciclo` e preenchido automaticamente em `persistir_scores.py`.

## Clustering (`clustering.py`)
Agrupa ofertas similares usando DBSCAN baseado em:
- Taxa, spread, prazo, volume, rating
- `eps=0.6`, `min_samples=2`

Usado pelo pipeline para identificar peer groups e pelo endpoint `/ofertas` (campo `cluster`).

## Decodificador de Lastro (`lastro_decoder.py`)
Interpreta descricoes de lastro de CRI/CRA para extrair:
- Tipo de ativo (imobiliario, agro, direitos creditarios)
- Setor economico
- Concentracao vs pulverizacao

## Motor Matematico (`math_engine.py`)
Funcoes de calculo financeiro:
- `to_tea()` — Converte taxa para TEA (Taxa Efetiva Anual)
- `calcular_premio_credito()` — Premio sobre a curva DI
- `calcular_spread_vs_benchmark()` — Spread vs benchmark
- `calcular_urgency_score()` — Urgencia baseada em prazo restante
- `interpolar_vertice_di()` — Interpolacao linear da curva DI
- `normalizar_por_percentil()` — Normalizacao estatistica

## Avaliacao de Oportunidade (`opportunity_evaluator.py`)
Analisa se uma oferta esta atrativa vs mercado:
- Compara taxa vs curva de credito
- Avalia premio por rating e prazo
- Gera sinal: `oportunidade_alta`, `oportunidade_media`, `pouca_oportunidade`

Endpoint: `GET /offer/{codigo}/opportunity`

## Mapeamento de Produtos (`produto_map.py`)
Normaliza nomes de produtos financeiros:
- `deb` / `debentures` → `debenture`
- `cri` / `certificado_recebiveis_imobiliarios` → `cri`
- `cra` / `certificado_recebiveis_agronegocio` → `cra`
- `fii` / `fundos_imobiliarios` → `fii`

Usado por pipeline, API e coletores.

## Recomendacao / Briefing (`recomendacao.py`)
Gera briefing textual de oferta:
- `gerar_briefing_oferta()` — Resumo executivo com score, rating, spread, urgencia
- Usado pelo endpoint `GET /ofertas/{codigo}/briefing`

## Relatorios (`relatorio.py`)
Geracao de relatorios PDF:
- `gerar_relatorio_research()` — Relatorio de pesquisa com todas as ofertas analisadas
- `gerar_relatorio_carteira()` — Carteira recomendada por perfil

Endpoint: `POST /analytics/relatorio`

## Backtest (`backtest.py`)
Validacao estatistica dos modelos de score:
- `backtest_score()` — Distribuicao, media, desvio padrao dos scores
- `calcular_fair_value_spread()` — Regressao linear score × spread para precificacao justa

Endpoint: `GET /analytics/backtest`

## Sentimento (`sentiment.py`)
Analise de sentimento de emissores via Groq LLM:
- Classifica noticias RSS e fatos relevantes CVM IPE
- Score agregado: positivo (>0.2), neutro (±0.2), negativo (<-0.2)
- Cache de 6h por emissor

Endpoint: `GET /offer/{codigo}/sentiment`

## Sistema de Alertas (`alertas.py`)
Gera alertas competitivos quando:
- Oferta do concorrente sem cobertura BTG
- Spread muito fora da media
- Emissor lancando oferta frequente sem participacao BTG

Integrado ao scheduler para geracao automatica pos-coleta.

## Scores Detalhados

### Score RF (`score_rf.py`)
Criterios para renda fixa: premio sobre curva, rating, garantia, liquidez, prazo.

### Score RV (`score_rv.py`)
Criterios para renda variavel/FIIs: dividend yield, P/VP, vacancia, gestao.

### Score FII (`score_fii.py`)
Especifico para emissoes de FIIs: qualidade do ativo, gestor, segmento.

### Score ML (`score_ml.py`)
Modelo sklearn treinado com dados historicos. Endpoints: `POST /ml/treinar`, `POST /ml/prever/{codigo}`.

### Score XGBoost (`score_xgb.py`)
Modelo XGBoost com explainability SHAP. Endpoints: `POST /ml/treinar`, `POST /ml/prever/{codigo}`, `GET /ml/explicar/{codigo}`.
