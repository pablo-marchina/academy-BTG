# Fluxo de Dados - BTG Intelligence

## Fluxo Principal

```
FONTES EXTERNAS
    |
    v
COLETORES (30 assincronos)
    |  asyncio.gather()
    v
RawOffer[] + RawDocument[] + MacroContext
    |
    v
EXTRACAO DE DOCUMENTOS
    |  PyMuPDF + pdfplumber + Groq LLM
    v
Campos extraidos (56 campos)
    |
    v
PERSISTENCIA (SQLite)
    |  Deduplicacao + Reconciliacao + Enriquecimento FII
    v
11 tabelas populadas
    |
    v
ANALISE
    |  Derivados -> Normalizacao -> Score -> Clusterizacao
    v
Ofertas com score, cluster, spreads
    |
    v
PERSISTENCIA DE SCORES
    |  ScoreLog + Complementos
    v
Dados completos no banco
    |
    v
GRAPHRAQ INDEX
    |  Qdrant + sentence-transformers
    v
Vector store + GraphRAG
    |
    v
DETECCAO PRE-PUBLICA
    |  Securitizadoras + RI
    v
Sinais de novas ofertas
    |
    v
ALERTAS MULTICANAL
    |  Telegram + Slack + WhatsApp + Webhook
    v
Notificacoes enviadas
    |
    v
SINTESE
    |  Resumo da execucao
    v
Relatorio final
```

## Fluxo de Requisicao (API -> Frontend)

```
REACT FRONTEND
    |  fetch() via proxy /api -> :8000
    v
FASTAPI ENDPOINT
    |  Auth check (se habilitado)
    v
QUERY SQLAlchemy
    |  Session + model.query()
    v
RESPONSE Pydantic
    |  OfertaResponse / Oferta360Response
    v
JSON para o frontend
    |
    v
REACT COMPONENT
    |  Renderizacao com Recharts + CSS
    v
Tela do usuario
```

## Fluxo de Dados do Score

```
Oferta bruta (DB)
    |
    v
derivar_oferta_dict()
    |  Calcula campos derivados (prazo_meses, spread_bps, etc.)
    v
normalizar_oferta()
    |  Converte taxas para base comum (CDI, IPCA, PRE)
    v
calcular_score()
    |  12 criterios com pesos configuraveis
    v
Score 0-100 + Decomposicao
    |
    v
clusterizar_ofertas()
    |  K-means para grupos de pares
    v
Oferta com score + cluster
```

## Fluxo de Dados do XAI Waterfall

```
Oferta + dados macro
    |
    v
obter_xai_para_oferta()
    |
    v
Decompor taxa em:
  - Taxa base (CDI/IPCA/PRE)
  - Premio por rating
  - Premio por prazo
  - Premio por garantia
  - Premio por liquidez
    |
    v
Waterfall visual (frontend Recharts)
```
