# BTG Intelligence — Arquitetura

## Visão Geral

Sistema multi-agente para coleta, análise e comparação de ofertas primárias de
renda fixa brasileiras. Orquestrado por LangGraph, com agentes especializados
para coleta, análise, matching e geração de relatórios.

```mermaid
flowchart TD
    subgraph Coleta
        ANBIMA[ANBIMA API]
        CVM[CVM Dados Abertos]
        BCB[BCB SGS + Focus]
        PLAT[Plataformas Web]
        SEC[Securitizadoras]
        RI[Sites RI]
        WA[WhatsApp Webhook]
    end

    subgraph Pipeline
        COL[Agente Coletor]
        EXT[Agente Extrator]
        PER[Persistir]
        ANA[Agente Analista]
        SCORE[Persistir Scores]
        GRAPH[GraphRAG Index]
    end

    subgraph Analytics
        NORM[Normalização]
        SCORE_CALC[Score 7 dimensões]
        CLUSTER[Clustering DBSCAN]
        MATCH[Perfil Investidor]
        ML[Ridge / XGBoost]
        DRIFT[Drift Monitor]
        CI[Competitive Intel]
    end

    subgraph Storage
        SQLITE[(SQLite)]
        QDRANT[(Qdrant Vector)]
        GRAFO[GraphRAG Memória]
    end

    subgraph Interface
        API[FastAPI]
        DASH[Streamlit]
        AGENT[ReAct Agent]
        ALERT[Telegram/Slack/WhatsApp]
    end

    ANBIMA --> COL
    CVM --> COL
    BCB --> COL
    PLAT --> COL
    SEC --> COL
    RI --> COL
    WA --> COL

    COL --> EXT
    EXT --> PER
    PER --> SQLITE
    PER --> ANA
    ANA --> NORM
    ANA --> SCORE_CALC
    ANA --> CLUSTER
    ANA --> SCORE
    SCORE --> SQLITE
    SCORE --> GRAPH
    GRAPH --> QDRANT
    GRAPH --> GRAFO

    SQLITE --> API
    SQLITE --> DASH
    SQLITE --> MATCH
    SQLITE --> ML
    SQLITE --> DRIFT
    SQLITE --> CI

    GRAFO --> AGENT
    QDRANT --> AGENT
    API --> DASH
    AGENT --> DASH
```

## Stack Tecnológica

| Componente | Tecnologia | Versão |
|-----------|------------|--------|
| Orquestrador | LangGraph | 1.2+ |
| LLM | Groq Llama 4 Scout | via API |
| Embeddings | BERTimbau large (`neuralmind/bert-large-portuguese-cased`) | 1024d |
| Vector Store | Qdrant | 1.17+ |
| ORM | SQLAlchemy 2.0 | Async |
| API | FastAPI | 0.136+ |
| Dashboard | Streamlit | 1.35+ |
| Validação | Pydantic | 2.11+ |
| ML | scikit-learn / XGBoost | — |

## Decisões de Arquitetura

1. **LangGraph em vez de CrewAI**: Pipeline determinístico e testável
2. **Qdrant em vez de ChromaDB**: Performance em disco, disk mode
3. **SQLite em vez de PostgreSQL**: Simplicidade para o escopo do projeto
4. **Groq em vez de OpenAI**: Custo 3-4x menor, velocidade superior
5. **BERTimbau large para embeddings**: modelo em portugues alinhado a colecoes Qdrant de 1024 dimensoes
