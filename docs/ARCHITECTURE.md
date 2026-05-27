# Arquitetura

## Visao geral

O BTG Intelligence e dividido em quatro camadas:

1. Frontend React para exploracao das ofertas.
2. API FastAPI para consulta, operacoes e integracao com analytics.
3. Pipeline LangGraph para coleta, extracao, persistencia, score e GraphRAG.
4. Armazenamento local com SQLite, arquivos de apoio e Qdrant opcional.

```mermaid
flowchart TD
    UI["React + Vite"] --> API["FastAPI"]
    API --> DB[("SQLite")]
    API --> AG["GraphRAG / ReAct Agent"]
    API --> AN["Analytics"]

    subgraph Pipeline
        COL["Coletar"]
        EXT["Extrair documentos"]
        PER["Persistir"]
        SCORE["Analisar e pontuar"]
        GRAPH["Indexar GraphRAG"]
        ALERT["Alertar"]
    end

    subgraph Fontes
        CVM["CVM"]
        BCB["BCB"]
        ANBIMA["ANBIMA"]
        TES["Tesouro"]
        BRAPI["BRAPI"]
        RSS["RSS / noticias"]
    end

    CVM --> COL
    BCB --> COL
    ANBIMA --> COL
    TES --> COL
    BRAPI --> COL
    RSS --> COL
    COL --> EXT --> PER --> SCORE --> GRAPH --> ALERT
    PER --> DB
    SCORE --> DB
    GRAPH --> AG
```

## Frontend

O frontend e uma SPA React com rotas para Dashboard, Screener RF, Macro, Comparar e Raio-X. Ele nao possui login e nao envia headers de autenticacao.

## Backend

FastAPI centraliza os endpoints de ofertas, macro, qualidade, pipeline, ML, competitivo e GraphRAG. Em desenvolvimento/entrega local a API deve rodar com `API_AUTH_DISABLED=true`; em ambientes protegidos o backend ainda pode validar Bearer token.

## Dados

- SQLite: persistencia principal local.
- Qdrant: busca vetorial/GraphRAG quando configurado.
- `data/`: diretorio de execucao local, ignorado para bases, caches e arquivos gerados.

## Decisoes

- React substitui a interface Streamlit na entrega.
- SQLite simplifica a execucao local.
- LangGraph mantem o pipeline deterministico e testavel.
- Fontes publicas reduzem dependencia de credenciais.
- Materiais de referencia externos foram removidos da entrega versionavel para manter o repositorio enxuto.
