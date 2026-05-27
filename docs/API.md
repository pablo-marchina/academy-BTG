# API - BTG Intelligence

Base local: `http://127.0.0.1:8000`

Para a entrega local, use `API_AUTH_DISABLED=true`. O frontend React nao envia `Authorization`.

## Saude

```bash
curl http://127.0.0.1:8000/health
```

## Ofertas

```bash
curl "http://127.0.0.1:8000/ofertas?produto=debenture&score_min=50&limite=10"
curl "http://127.0.0.1:8000/ofertas/BRENEVDBSOR8/360"
curl "http://127.0.0.1:8000/ofertas/BRENEVDBSOR8/evidencias"
curl "http://127.0.0.1:8000/ofertas/BRENEVDBSOR8/briefing"
```

## Macro

```bash
curl "http://127.0.0.1:8000/macro"
curl "http://127.0.0.1:8000/macro/calendar"
```

## Qualidade

```bash
curl "http://127.0.0.1:8000/qualidade/ofertas?produto=fii&limite=50"
curl -X POST "http://127.0.0.1:8000/complementos/gerar"
```

## Matching e comparacao

```bash
curl -X POST "http://127.0.0.1:8000/match?perfil=conservador&limite=5"
curl "http://127.0.0.1:8000/competitivo/coverage"
curl "http://127.0.0.1:8000/competitivo/gaps"
curl "http://127.0.0.1:8000/competitivo/share"
curl "http://127.0.0.1:8000/competitivo/pricing"
```

## ML e explicabilidade

```bash
curl -X POST "http://127.0.0.1:8000/ml/treinar"
curl -X POST "http://127.0.0.1:8000/ml/prever/BRENEVDBSOR8"
curl "http://127.0.0.1:8000/ml/explicar/BRENEVDBSOR8"
curl "http://127.0.0.1:8000/ml/drift"
curl -X POST "http://127.0.0.1:8000/ml/drift/refresh"
curl "http://127.0.0.1:8000/ml/anomalias"
curl "http://127.0.0.1:8000/offer/BRENEVDBSOR8/xai"
curl "http://127.0.0.1:8000/offer/BRENEVDBSOR8/anomalias"
```

## GraphRAG

```bash
curl -X POST "http://127.0.0.1:8000/graphrag/query" \
  -H "Content-Type: application/json" \
  -d '{"query":"quais ofertas o BTG coordenou?"}'
```

## Pipeline

```bash
curl -X POST "http://127.0.0.1:8000/pipeline/run?force=true"
curl "http://127.0.0.1:8000/pipeline/historico?limite=5"
```

## Metricas

```bash
curl "http://127.0.0.1:8000/metrics"
```

## Observacao de seguranca

O backend ainda suporta Bearer token para ambientes protegidos. Essa camada fica fora do fluxo do frontend de entrega e pode ser reativada removendo `API_AUTH_DISABLED=true`.
