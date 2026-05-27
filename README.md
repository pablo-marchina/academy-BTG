# BTG Intelligence

[![CI](https://github.com/pablo-marchina/academy-BTG/actions/workflows/ci.yml/badge.svg)](https://github.com/pablo-marchina/academy-BTG/actions/workflows/ci.yml)

Sistema multiagente para coleta, analise e comparacao de ofertas primarias brasileiras com dados reais e rastreaveis.

## Coleta Inteligente

| Fonte | Dados | Prioridade |
|-------|-------|------------|
| CVM SRE | Ofertas registradas, detalhes e PDFs | 1 |
| ANBIMA | Debentures, CRI, CRA, FII e FIP quando credenciais existirem | 1 |
| CVM IPE | Documentos de emissao | 2 |
| CVM Oferta | Ofertas registradas em base aberta | 2 |
| Plataformas | BTG, XP e Genial | 3-4 |
| JinaScraper | Scraping via r.jina.ai | 3 |
| BCB | SELIC, IPCA, Focus e curva DI | Macro |

## Uso

Instale as dependencias Python em um ambiente virtual:

```bash
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

```bash
python main.py                  # coleta e analise dos ultimos 30 dias
python main.py --dias 7         # coleta dos ultimos 7 dias
python main.py --sem-pdfs       # coleta sem baixar PDFs
python main.py --apenas-macro   # coleta macro BCB
python main.py --treinar-ml     # treinar modelos ML
python main.py --chat           # modo conversacional
```

Dashboard:

```bash
streamlit run streamlit_app.py
```

API:

```bash
uvicorn src.api.app:app --reload
```

Frontend React:

```bash
cd frontend
npm ci
npm run build
npm run dev
```

Se o `npm` global da maquina estiver indisponivel, use os binarios locais apos instalar dependencias:

```bash
.\node_modules\.bin\tsc.cmd -b
.\node_modules\.bin\vite.cmd build
.\node_modules\.bin\vite.cmd --host 0.0.0.0
```

## Testes

```bash
pytest -q
.\venv\Scripts\python.exe -m pytest tests -q -m "not live" --tb=short
.\venv\Scripts\python.exe -m ruff check src tests --ignore=E501,F403,F401,E402,E701,F841,W291
$env:RUN_LIVE_TESTS="1"; pytest -q -m live
```

Os testes `live` validam fontes externas reais e precisam ser habilitados explicitamente.

Os testes locais usam um SQLite temporario em `.pytest_tmp/` para nao depender do banco de demonstracao em `data/`.

## Politica de Dados

O projeto nao estima nem aproxima dados financeiros. Campos entram quando sao observados em fonte identificada, conectados com auditoria ou calculados por derivacao rastreavel a partir de insumos reais. Derivados nunca sao marcados como observados: cada um registra formula, insumos, fontes dos insumos, confianca e eventuais conflitos.

Exemplos de derivados auditaveis:

- `p_vp = preco_tela / valor_patrimonial_por_cota`.
- `valor_patrimonial_por_cota = patrimonio_liquido / numero_cotas`.
- `desconto_premio_tela_pct = (preco_tela - preco_oferta) / preco_tela * 100`.
- `volume_mm = valor_total / 1_000_000`.
- `taxa_liquida` pela tabela regressiva de IR.

Quando a fonte gratuita nao fornece um campo e nao ha insumos suficientes para derivar, o sistema mostra a lacuna como indisponivel com motivo explicito.

## Artefatos Locais

Arquivos gerados por execucao, como bancos SQLite, PDFs baixados, Qdrant local, logs, coverage, caches, builds e artifacts, nao fazem parte da entrega versionavel. Eles permanecem ignorados por `.gitignore` e podem existir na maquina local sem serem removidos pela preparacao da entrega.

## Indicadores FII

O pipeline consulta fontes reais para enriquecer FIIs:

- B3: lista de FIIs listados.
- CVM Dados Abertos: `fie-medidas`, `fii-doc-inf_mensal` e `adm_fii-cad`.
- Fundamentus: DY, P/VP, preco, patrimonio e segmento quando disponiveis.

O enriquecimento registra `fonte_indicadores_fii` e `fontes_indicadores_fii` no metadata de cada oferta.

`FII_INDICADORES_PATH` fica vazio por padrao e so deve ser preenchido quando o time tiver uma exportacao local validada.

## Endpoints

| Rota | Descricao |
|------|-----------|
| `GET /ofertas` | Lista ofertas |
| `GET /ofertas/{codigo}` | Detalhe da oferta |
| `GET /ofertas/{codigo}/360` | Visao completa com score, documentos e evidencias |
| `GET /qualidade/ofertas` | Completude, lacunas e fontes por campo |
| `GET /macro` | Dados macroeconomicos |
| `POST /match` | Matching por perfil de investidor |
| `POST /pipeline/run` | Executa pipeline real |
| `POST /graphrag/query` | Consulta GraphRAG |

## Configuracao

Copie `.env.example` para `.env` e configure:

- `GROQ_API_KEY` para recursos de LLM.
- `ANBIMA_CLIENT_ID` / `ANBIMA_CLIENT_SECRET` se houver credenciais.
- `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` se alertas forem usados.
- `FII_INDICADORES_PATH` apenas para arquivo local validado.

## Documentacao

- [Arquitetura](docs/ARCHITECTURE.md)
- [Pipeline](docs/PIPELINE.md)
- [API](docs/API.md)
- [Agentes](docs/AGENTS.md)
- [Entrega](docs/ENTREGA.md)

## Licenca

Proprietario - BTG Pactual
