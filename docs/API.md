# API - BTG Intelligence

Base local: `http://127.0.0.1:8000`

Para entrega local, use `API_AUTH_DISABLED=true`. O frontend React nao envia `Authorization` por padrao, mas aceita `VITE_API_KEY`.

Autenticacao: `Authorization: Bearer <api_key>` (opcional em dev, obrigatoria em prod)

---

## Saude e Metadados

```bash
curl http://127.0.0.1:8000/
curl http://127.0.0.1:8000/health
curl http://127.0.0.1:8000/metrics
```

`/health` retorna: `status`, `version`, `database`, `ultima_coleta` (timestamp da última execução do pipeline), `scheduler_ativo` (bool indicando se a coleta automática está rodando).

---

## Ofertas

```bash
# Listar ofertas (com filtros)
curl "http://127.0.0.1:8000/ofertas?produto=debenture&score_min=50&limite=10"

# Visao 360 (completa: score_log, documentos, evidencias, prospecto_url)
curl "http://127.0.0.1:8000/ofertas/BRENEVDBSOR8/360"

# Evidencias extraidas
curl "http://127.0.0.1:8000/ofertas/BRENEVDBSOR8/evidencias"

# Briefing executivo (markdown)
curl "http://127.0.0.1:8000/ofertas/BRENEVDBSOR8/briefing"

# Oferta individual
curl "http://127.0.0.1:8000/ofertas/BRENEVDBSOR8"
```

---

## Macro

```bash
# Indicadores macro (SELIC, IPCA, IGP-M, regime, curva DI)
curl "http://127.0.0.1:8000/macro"

# Calendario economico + feriados B3
curl "http://127.0.0.1:8000/macro/calendar"
```

---

## Qualidade e Complementos

```bash
# Qualidade das ofertas (completude, evidencias, lacunas)
curl "http://127.0.0.1:8000/qualidade/ofertas?produto=fii&limite=50"

# Gerar complementos para preencher lacunas
curl -X POST "http://127.0.0.1:8000/complementos/gerar"
curl -X POST "http://127.0.0.1:8000/complementos/gerar?codigo=BRENEVDBSOR8"
```

---

## Matching e Comparacao

```bash
# Matching por perfil de investidor
curl -X POST "http://127.0.0.1:8000/match?perfil=conservador&limite=5"

# Inteligencia competitiva
curl "http://127.0.0.1:8000/competitivo/coverage"
curl "http://127.0.0.1:8000/competitivo/gaps"
curl "http://127.0.0.1:8000/competitivo/share"
curl "http://127.0.0.1:8000/competitivo/pricing"

# Ofertas que o BTG nao cobre
curl "http://127.0.0.1:8000/competitive/ofertas-sem-btg"

# Gaps entre BTG e mercado
curl "http://127.0.0.1:8000/competitive/gaps-btg-mercado"

# Taxa media por indexador
curl "http://127.0.0.1:8000/competitive/taxa-media/IPCA"

# Historico do emissor por CNPJ
curl "http://127.0.0.1:8000/competitive/historico-emissor/12345678000199"
```

---

## ML, XAI e Explicabilidade

```bash
# Treinar modelos ML
curl -X POST "http://127.0.0.1:8000/ml/treinar"

# Prever score (ML)
curl -X POST "http://127.0.0.1:8000/ml/prever/BRENEVDBSOR8"

# Explicacao detalhada
curl "http://127.0.0.1:8000/ml/explicar/BRENEVDBSOR8"

# XAI Waterfall (decomposicao da taxa)
curl "http://127.0.0.1:8000/offer/BRENEVDBSOR8/xai"

# Oportunidade
curl "http://127.0.0.1:8000/offer/BRENEVDBSOR8/opportunity"

# Anomalias
curl "http://127.0.0.1:8000/offer/BRENEVDBSOR8/anomalias"
curl "http://127.0.0.1:8000/ml/anomalias"

# Drift monitoring
curl "http://127.0.0.1:8000/ml/drift"
curl -X POST "http://127.0.0.1:8000/ml/drift/refresh"
```

---

## GraphRAG

```bash
# Consulta semantica em linguagem natural
curl -X POST "http://127.0.0.1:8000/graphrag/query" \
  -H "Content-Type: application/json" \
  -d '{"query":"quais ofertas o BTG coordenou?"}'

# Busca textual
curl "http://127.0.0.1:8000/search?q=debenture+energia&produto=fii&limite=10"
```

---

## Pipeline

```bash
# Executar pipeline de coleta completo
curl -X POST "http://127.0.0.1:8000/pipeline/run?force=true"

# Historico de execucoes
curl "http://127.0.0.1:8000/pipeline/historico?limite=5"

# Status do scheduler automatico
curl "http://127.0.0.1:8000/pipeline/scheduler/status"
```

---

## Analytics

```bash
# Backtest dos scores historicos
curl "http://127.0.0.1:8000/analytics/backtest"

# Relatorio research
curl -X POST "http://127.0.0.1:8000/analytics/relatorio?tipo=research"

# Tipo nao suportado retorna status de erro explicito
curl -X POST "http://127.0.0.1:8000/analytics/relatorio?tipo=carteira"

# Sentimento do emissor
curl "http://127.0.0.1:8000/offer/BRENEVDBSOR8/sentiment"

# Historico de score de uma oferta
curl "http://127.0.0.1:8000/analytics/score/BRENEVDBSOR8/historico"
```

---

## Mercado Secundario e Taxas

```bash
# Taxas de mercado secundario ANBIMA (CRI, CRA, debentures)
curl "http://127.0.0.1:8000/competitive/secundario/CRI"

# Curva do Tesouro Direto
curl "http://127.0.0.1:8000/macro/tesouro"

# Dados BRAPI (cotacoes acionarias)
curl "http://127.0.0.1:8000/market/brapi/PETR4"

# Cotacao de FII via Yahoo Finance
curl "http://127.0.0.1:8000/market/fii/KNRI11"
```

Quando uma fonte externa esta indisponivel, sem permissao ou com recurso removido, esses endpoints retornam colecoes vazias ou objeto `dados` vazio em vez de derrubar a API.

---

## Prospectos (PDF)

```bash
# Descobrir prospectos para uma oferta
curl -X POST "http://127.0.0.1:8000/prospecto/discovery/BRENEVDBSOR8"

# Baixar prospecto
curl -X POST "http://127.0.0.1:8000/prospecto/baixar/BRENEVDBSOR8"

# Extrair termos do prospecto via LLM
curl -X POST "http://127.0.0.1:8000/prospecto/extrair/BRENEVDBSOR8"
```

---

## Alertas

```bash
# Listar alertas
curl "http://127.0.0.1:8000/api/v1/alerts"

# Obter alerta especifico
curl "http://127.0.0.1:8000/api/v1/alerts/1"

# Marcar como lido
curl -X POST "http://127.0.0.1:8000/api/v1/alerts/1/read"

# Descartar alerta
curl -X POST "http://127.0.0.1:8000/api/v1/alerts/1/dismiss"

# Remover alerta
curl -X DELETE "http://127.0.0.1:8000/api/v1/alerts/1"
```

---

## Admin

```bash
# Backfill de complementos
curl -X POST "http://127.0.0.1:8000/backfill"

# Enriquecer todas as ofertas
curl -X POST "http://127.0.0.1:8000/enriquecer"
```

---

## Webhooks

```bash
# Webhook WhatsApp (Meta Cloud API)
curl -X POST "http://127.0.0.1:8000/webhook/whatsapp" \
  -H "Content-Type: application/json" \
  -d '{"object":"whatsapp_business_account","entry":[]}'

# Verificacao do webhook (GET)
curl "http://127.0.0.1:8000/webhook/whatsapp?hub.mode=subscribe&hub.verify_token=meu_token&hub.challenge=123"
```

---

## Estatisticas

```bash
curl "http://127.0.0.1:8000/stats"
```

`/stats` retorna: `total_ofertas`, `com_score`, `score_medio`, `ultima_coleta` (timestamp da ultima execucao do pipeline). O endpoint inicializa/verifica o schema antes da consulta e registra stack trace em log se houver falha.
