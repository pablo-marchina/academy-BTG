# BTG Intelligence — Financial Analytics

Financial intelligence platform for monitoring Brazilian primary-market offerings and comparing yield spreads, credit premiums and financial benchmarks. Developed in the context of the Inteli Academy case.

**Technical focus:** Python, FastAPI, LangGraph, React, data ingestion and financial mathematics; rate normalization, yield/spread calculations and explainable scoring.

**Evaluation:** the repository contains financial calculation logic and documentation. Treat source availability, calculated scores and operational readiness as separate claims. No investment performance or institutional adoption is implied.

*The original project documentation, setup instructions and institutional context are preserved below.*

## Mathematical engine and product flow

```mermaid
flowchart LR
 A[Offer and public market data] --> B[Normalization and enrichment]
 B --> C[Effective rates and DI interpolation]
 C --> D[Spreads and credit benchmarks]
 D --> E[Scoring and explainable comparison]
```

| Implemented calculation | Inspect |
| --- | --- |
| Annual effective rate | `to_tea` |
| Business to calendar days | `du_to_dc` — documented approximation |
| DI curve interpolation | `interpolar_vertice_di` |
| Credit premium and benchmark spread | `calcular_premio_credito`, `calcular_spread_vs_benchmark` |
| Percentile normalization | `calcular_percentile`, `normalizar_por_percentil` |

For example, the IPCA-plus conversion compounds the inflation rate and real spread rather than simply adding them: at 4% inflation and 6% real spread, the nominal rate is 10.24% under this calculation. These illustrative inputs are not market quotes.

[Inspect the engine](src/analytics/math_engine.py) · [Original tests](tests/test_math_engine.py) · [Technical case study](https://pablo-marchina.github.io/case-studies.html#btg).


---

# BTG Intelligence

Plataforma para monitorar, enriquecer, analisar e comparar ofertas primarias do mercado brasileiro. O projeto combina uma API FastAPI, pipeline LangGraph, coletores de dados publicos/privados, motores analiticos e um frontend React para operacao diaria.

## O Que Entrega

- Coleta ofertas e documentos da CVM, CVM SRE, ANBIMA, plataformas publicas, Jina, securitizadoras, RI de emissores e agencias de rating.
- Enriquece ofertas com macro BCB/Focus, curva do Tesouro, taxas secundarias ANBIMA, CNPJ publico, cadastro CVM de FIIs, DFP de emissores, Fundamentus e Yahoo Finance.
- Normaliza taxas, calcula spreads, score de atratividade, confianca, clusters de pares, alertas competitivos e explicabilidade XAI.
- Persiste historico em SQLite local e expoe endpoints para cockpit, screener, qualidade, operacoes e consultas GraphRAG.
- Tolera fontes externas instaveis: 403/404/timeouts de provedores viram fonte vazia ou indisponivel, sem derrubar a pipeline.

## Stack

- Backend: Python 3.11+, FastAPI, SQLAlchemy, LangGraph, APScheduler
- Frontend: React, TypeScript, Vite, Recharts
- Dados: SQLite local, Qdrant opcional, CVM, BCB, ANBIMA, Tesouro, BrasilAPI, Fundamentus, Yahoo Finance, BRAPI, RSS
- IA: Groq/LLM para extracao de documentos, sintese e GraphRAG

## Requisitos

- Python 3.11+
- Node.js 18+
- PowerShell no Windows
- Credenciais opcionais para Groq, ANBIMA, Telegram, Slack e WhatsApp

Sem credenciais externas, o sistema ainda roda em modo local e pula ou degrada fontes protegidas.

## Configuracao

```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
```

Para desenvolvimento local, mantenha no `.env`:

```dotenv
ENV=development
API_AUTH_DISABLED=true
SQLITE_PATH=data/btg_intelligence.db
```

Para ambiente com autenticacao, defina `API_AUTH_DISABLED=false` e preencha `API_KEYS` com uma ou mais chaves separadas por virgula.

## Como Rodar

Backend:

```powershell
.\venv\Scripts\uvicorn.exe src.api.app:app --host 127.0.0.1 --port 8000
```

Frontend:

```powershell
cd frontend
npm ci
.\node_modules\.bin\vite.cmd --host 127.0.0.1 --port 5174
```

Acesse `http://127.0.0.1:5174`.

## Operacao da Pipeline

Executar pipeline pela API:

```powershell
Invoke-RestMethod -Method Post "http://127.0.0.1:8000/pipeline/run?force=true"
```

Checar saude, estatisticas e historico:

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/health"
Invoke-RestMethod "http://127.0.0.1:8000/stats"
Invoke-RestMethod "http://127.0.0.1:8000/pipeline/historico?limite=20"
```

O scheduler e iniciado junto com a API. Ele respeita `COLETA_INTERVALO_MINUTOS`, `COLETA_MAX_AGE_HOURS` e `COLETA_STARTUP_CATCHUP`.

## Estrutura

```text
src/          Backend, API, coletores, agentes, analytics, banco e notificadores
frontend/     Aplicacao React principal
tests/        Testes automatizados unitarios e regressivos
scripts/      Utilitarios de coleta, auditoria, backfill e exportacao
docs/         Documentacao tecnica, API, pipeline e guia de uso
data/         SQLite, PDFs, caches locais e artefatos ignorados pelo Git
logs/         Logs locais de execucao
```

## Comandos Uteis

```powershell
pytest -q
pytest -q tests\test_pipeline_stabilization.py tests\test_api.py tests\test_pipeline.py tests\test_collectors.py
ruff check src tests
cd frontend
.\node_modules\.bin\tsc.cmd -b
.\node_modules\.bin\vite.cmd build
```

## Fontes e Degradacao Esperada

- ANBIMA pode retornar 403 quando a credencial nao tem permissao para `pu-mtm` ou `ettj`; a pipeline segue sem esses dados.
- Tesouro e ANBIMA secundario podem retornar 404 por mudanca de recurso; os coletores retornam lista vazia.
- BTG/Genial podem dar timeout em Playwright; Jina continua como fallback paralelo.
- BCB SGS pode falhar em bloco quando uma serie nao existe; o coletor tenta series individualmente.

Esses casos aparecem em logs e relatorios de expansao, mas nao devem causar 500 na API nem abortar a execucao completa.

## Documentacao

- [Indice de docs](docs/README.md)
- [Guia do usuario](docs/GUIA_DO_USUARIO.md)
- [API](docs/API.md)
- [Arquitetura](docs/ARCHITECTURE.md)
- [Pipeline](docs/PIPELINE.md)
- [Coletores](docs/COLLECTORS.md)
- [Configuracao](docs/CONFIG.md)
- [Banco de dados](docs/DATABASE.md)

## Licenca

Uso academico/proprietario para o case BTG.
