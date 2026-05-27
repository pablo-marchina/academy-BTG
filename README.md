# BTG Intelligence

Plataforma para monitorar, analisar e comparar ofertas primarias do mercado brasileiro, cobrindo renda fixa, renda variavel e fundos imobiliarios. O projeto combina API FastAPI, pipeline LangGraph, coletores de dados, motores analiticos e frontend React.

## Stack

- Backend: Python 3.11+, FastAPI, SQLAlchemy, LangGraph
- Frontend: React, TypeScript, Vite, Recharts
- Dados: SQLite local, Qdrant opcional, fontes publicas CVM/BCB/ANBIMA/Tesouro/BRAPI/RSS
- IA: Groq para extracao, sintese e agente GraphRAG

## Como rodar

```powershell
# Backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
$env:API_AUTH_DISABLED='true'
.\venv\Scripts\uvicorn.exe src.api.app:app --host 127.0.0.1 --port 8000
```

```powershell
# Frontend
cd frontend
npm ci
.\node_modules\.bin\vite.cmd --host 127.0.0.1 --port 5174
```

Acesse `http://127.0.0.1:5174`.

## Estrutura

```text
src/          Backend, coletores, agentes, analytics e API
frontend/     Aplicacao React principal
tests/        Testes automatizados
scripts/      Utilitarios de coleta, auditoria e exportacao
docs/         Documentacao tecnica, API, pipeline e guia de uso
data/         Dados locais e caches de execucao ignorados pelo Git
```

## Frontend sem autenticacao

O frontend de entrega nao envia `Authorization` nem usa `VITE_API_KEY`. Para uso local, rode a API com `API_AUTH_DISABLED=true`. A autenticacao do backend continua disponivel para ambientes que precisem dela, mas nao faz parte do fluxo do frontend.

## Comandos uteis

```powershell
pytest -q
ruff check src tests
cd frontend
.\node_modules\.bin\tsc.cmd -b
.\node_modules\.bin\vite.cmd build
```

## Documentacao

- [Indice de docs](docs/README.md)
- [Guia do usuario](docs/GUIA_DO_USUARIO.md)
- [API](docs/API.md)
- [Arquitetura](docs/ARCHITECTURE.md)
- [Pipeline](docs/PIPELINE.md)
- [Checklist de entrega](docs/ENTREGA.md)

## Licenca

Uso academico/proprietario para o case BTG.
