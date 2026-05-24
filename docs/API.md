# BTG Intelligence — API Reference

**Base URL:** `http://localhost:8000`
**Auth:** Bearer token via `Authorization: Bearer <api_key>` header

## Health

```bash
curl http://localhost:8000/health
# {"status":"ok","version":"0.6.0","database":"healthy"}
```

## Ofertas

```bash
# Listar ofertas
curl -H "Authorization: Bearer $KEY" "http://localhost:8000/ofertas?produto=debenture&score_min=50&limite=10"

# Detalhe de oferta
curl -H "Authorization: Bearer $KEY" "http://localhost:8000/ofertas/BRENEVDBSOR8"
```

## Macro

```bash
curl -H "Authorization: Bearer $KEY" "http://localhost:8000/macro"
# {"selic_atual":14.75,"ipca_12m":4.56,"regime_mercado":"aperto"}
```

## Matching

```bash
# Perfis: conservador, moderado, arrojado, digital, exclusiva, especializada, personalizada
curl -H "Authorization: Bearer $KEY" "http://localhost:8000/match?perfil=conservador&limite=5"
```

## ML

```bash
# Treinar modelos
curl -X POST -H "Authorization: Bearer $KEY" "http://localhost:8000/ml/treinar"

# Prever score para oferta
curl -X POST -H "Authorization: Bearer $KEY" "http://localhost:8000/ml/prever/BRENEVDBSOR8"

# Explicar predição
curl -H "Authorization: Bearer $KEY" "http://localhost:8000/ml/explicar/BRENEVDBSOR8"

# Drift monitoring
curl -H "Authorization: Bearer $KEY" "http://localhost:8000/ml/drift"

# Atualizar baseline
curl -X POST -H "Authorization: Bearer $KEY" "http://localhost:8000/ml/drift/refresh"
```

## GraphRAG

```bash
curl -X POST -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{"query":"quais ofertas o BTG coordenou?"}' \
  "http://localhost:8000/graphrag/query"
```

## Evidencias

```bash
# Evidencias documentais extraidas por campo
curl -H "Authorization: Bearer $KEY" \
  "http://localhost:8000/ofertas/BRENEVDBSOR8/evidencias"

# A visao 360 tambem inclui documentos, score e evidencias
curl -H "Authorization: Bearer $KEY" \
  "http://localhost:8000/ofertas/BRENEVDBSOR8/360"

# Briefing executivo em Markdown + JSON estruturado
curl -H "Authorization: Bearer $KEY" \
  "http://localhost:8000/ofertas/BRENEVDBSOR8/briefing"
```

## Qualidade

```bash
# Completude, lacunas e volume de evidencias por oferta
curl -H "Authorization: Bearer $KEY" \
  "http://localhost:8000/qualidade/ofertas?produto=fii&limite=50"
```

## Competitivo

```bash
# Coverage map (matriz distribuidor x produto)
curl -H "Authorization: Bearer $KEY" "http://localhost:8000/competitivo/coverage"

# Gap analysis (ofertas faltantes por distribuidor)
curl -H "Authorization: Bearer $KEY" "http://localhost:8000/competitivo/gaps"

# Market share
curl -H "Authorization: Bearer $KEY" "http://localhost:8000/competitivo/share"

# Pricing heatmap
curl -H "Authorization: Bearer $KEY" "http://localhost:8000/competitivo/pricing"
```

## WhatsApp Webhook

```bash
# GET: verificação do webhook
curl "http://localhost:8000/webhook/whatsapp?hub.mode=subscribe&hub.verify_token=SEU_TOKEN&hub.challenge=123"

# POST: receber mensagem
curl -X POST -H "Content-Type: application/json" \
  -d '{"entry":[{"changes":[{"value":{"messages":[{"type":"text","text":{"body":"Debênture Eneva CDI+2,15%"}}]}}]}]}' \
  "http://localhost:8000/webhook/whatsapp"
```

## Pipeline

```bash
# Executar demo FII deterministica sem dependencias externas
curl -X POST -H "Authorization: Bearer $KEY" \
  "http://localhost:8000/pipeline/run?demo=true&force=true"

# Histórico de execuções
curl -H "Authorization: Bearer $KEY" "http://localhost:8000/pipeline/historico?limite=5"
```

## Anomalias

```bash
# Listar anomalias detectadas
curl -H "Authorization: Bearer $KEY" "http://localhost:8000/ml/anomalias"
```

## Métricas

```bash
curl -H "Authorization: Bearer $KEY" "http://localhost:8000/metrics"
# Retorna métricas Prometheus
```
