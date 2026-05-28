# Arquitetura - BTG Intelligence

## Visao Geral

O BTG Intelligence e dividido em cinco camadas:

1. **Frontend React** para exploracao de ofertas, dashboard macro, screener RF, Raio-X 360 e chat GraphRAG.
2. **API FastAPI** com ~55 endpoints para consulta, operacoes e integracao com analytics.
3. **Pipeline LangGraph** com 9 nos para coleta, extracao, persistencia, analise, score, GraphRAG, deteccao, alertas e sintese.
4. **Motores Analiticos** com score (12 criterios), XAI waterfall, anomalias (v1/v2), matching, clustering, competitive intelligence, drift monitoring, **sentiment analysis**, **backtest**, **ciclo de vida**, **geracao de relatorios**.
5. **Scheduler automatico** via APScheduler para execucao periodica do pipeline.
5. **Armazenamento local** com SQLite (11 tabelas), Qdrant opcional (vector store) e arquivos PDF.

## Diagrama

```mermaid
flowchart TD
    UI["React + Vite"] --> API["FastAPI"]
    API --> DB[("SQLite")]
    API --> AG["GraphRAG / ReAct Agent"]
    API --> AN["Analytics"]
    API --> SCHED["Scheduler (APScheduler)"]
    SCHED --> COL
    
    subgraph Analytics
        SC["Score Engine"]
        XAI["XAI Waterfall"]
        ANOM["Anomalias"]
        MATCH["Matching"]
        CLUST["Clustering"]
        COMP["Competitive Intel"]
        DRIFT["Drift Monitor"]
        SENT["Sentiment"]
        BT["Backtest"]
        CICLO["Ciclo de Vida"]
        REL["Relatorios"]
    end

    subgraph Pipeline
        COL["Coletar"]
        EXT["Extrair"]
        PER["Persistir"]
        ANL["Analisar"]
        PSC["Persistir Scores"]
        GRAPH["GraphRAG Index"]
        DET["Detectar"]
        ALERT["Alertar"]
        SINT["Sintetizar"]
    end

    subgraph Coletores
        CVM["CVM"]
        BCB["BCB"]
        ANBIMA["ANBIMA"]
        TES["Tesouro"]
        BRAPI["BRAPI"]
        RSS["RSS"]
        FONTES["+25 outros"]
    end

    subgraph Notificadores
        SLACK["Slack"]
        TG["Telegram"]
        WA["WhatsApp"]
        WH["Webhook"]
    end

    CVM --> COL
    BCB --> COL
    ANBIMA --> COL
    TES --> COL
    BRAPI --> COL
    RSS --> COL
    FONTES --> COL
    COL --> EXT --> PER --> ANL --> PSC --> GRAPH --> DET --> ALERT --> SINT
    PER --> DB
    PSC --> DB
    ANL --> AN
    GRAPH --> AG
    ALERT --> SLACK
    ALERT --> TG
    ALERT --> WA
    ALERT --> WH
```

## Frontend

SPA React com rotas:
- `/` - Dashboard principal (Cockpit, Scoreboard, Macro, Comparar, Qualidade, Chat, Operacoes)
- `/raio-x/:codigo` - Visao 360 de uma oferta
- `/dashboard-macro` - Dashboard macroeconomico
- `/screener-rf` - Screener de renda fixa
- `/comparar` - Comparacao de ofertas

Nao possui login. Variavel `VITE_API_KEY` opcional para autenticacao.

## Backend

FastAPI com endpoints organizados em grupos: Ofertas, Macro, Qualidade, Match/Comparacao, ML/XAI, Pipeline, Competitive Intelligence, GraphRAG, Prospectos, Alertas, Admin, Webhooks.

Em desenvolvimento: `API_AUTH_DISABLED=true`. Em producao: valida Bearer token.

## Dados

- **SQLite**: persistencia principal (11 tabelas, 79+ colunas na tabela `ofertas`)
- **Qdrant**: busca vetorial/GraphRAG quando configurado
- **data/**: diretorio local para banco, PDFs, modelos ML, caches
- **metadata_json**: coluna JSON flexivel na tabela `ofertas` para dados nao-estruturados

## Decisoes Tecnicas

- React substitui interface Streamlit
- SQLite simplifica execucao local (sem dependencia de banco externo)
- LangGraph mantem pipeline deterministico e testavel
- Fontes publicas (CVM, BCB, ANBIMA) reduzem dependencia de credenciais
- Groq para extracao LLM (prospectos) e agente GraphRAG
- metadata_json como "sacola" para dados heterogeneos
