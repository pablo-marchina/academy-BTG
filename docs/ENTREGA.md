# Guia de Entrega

Este documento resume o estado do projeto para commit no GitHub e apresentacao.

## Escopo Entregue

- Pipeline multiagente com coleta, normalizacao, analise, persistencia, GraphRAG, deteccao e alertas.
- Modo demo FII deterministico para apresentacao offline.
- Score especializado para FIIs com DY, P/VP, liquidez, patrimonio, preco de oferta/tela e timing.
- Extracao documental com evidencias por campo, pagina, confianca e status de revisao.
- API FastAPI com ofertas, visao 360, evidencias, briefing executivo, qualidade, matching, ML, GraphRAG e competitivo.
- Dashboard Streamlit com cockpit, scoreboard, curva, comparacao, qualidade/lacunas, evidencias e briefing.
- Enriquecimento opcional de indicadores FII via arquivo HTML/CSV local em `FII_INDICADORES_PATH`.
- Testes offline separados de testes live para evitar dependencia de rede na validacao padrao.

## Como Rodar a Demo

```bash
python main.py --demo --sem-pdfs
streamlit run streamlit_app.py
```

Depois abra `http://localhost:8501`.

## Como Rodar a API

```bash
uvicorn src.api.app:app --reload --port 8000
```

Endpoints principais:

- `GET /ofertas`
- `GET /ofertas/{codigo}/360`
- `GET /ofertas/{codigo}/evidencias`
- `GET /ofertas/{codigo}/briefing`
- `GET /qualidade/ofertas`
- `POST /pipeline/run?demo=true&force=true`
- `POST /graphrag/query`

## Validacao

Validacao offline recomendada antes do commit:

```bash
pytest -q
```

Ultima validacao local registrada:

```text
122 passed, 1 skipped
```

Validacao com fontes externas reais:

```bash
$env:RUN_LIVE_TESTS="1"
pytest -q -m live
```

## Arquivos que Nao Devem Ir para o Git

Ja estao cobertos pelo `.gitignore`:

- `.env`
- `.coverage`
- `.pytest_cache/`
- `.mypy_cache/`
- `venv/`
- `logs/`
- `data/*.db`
- `data/*.json`
- `data/pdfs/`
- `data/qdrant/`
- `data/modelos/*.joblib`
- `desktop.ini`

## Observacoes para Commit

- A pasta `docs/` substitui um arquivo antigo chamado `docs` no historico Git.
- Os documentos de referencia em `docs/referencias/` fazem parte da entrega e devem ser versionados se o tamanho do PDF for aceito pelo GitHub.
- O modo demo nao depende de ANBIMA, Playwright, Hugging Face, Qdrant externo ou credenciais.
- Para uso conectado, configure `.env` a partir de `.env.example`.
