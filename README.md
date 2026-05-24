# BTG Intelligence

Sistema multi-agente para coleta, análise e comparação de ofertas primárias de renda fixa brasileiras.

## Coleta Inteligente

**7 fontes de dados em paralelo:**

| Fonte | Dados | Prioridade |
|-------|-------|------------|
| CVM SRE | Ofertas registradas + detalhes + PDFs | 1 |
| ANBIMA | Debêntures, CRI, CRA, FII, FIP (OAuth2) | 1 |
| CVM IPE | Documentos de emissão (prospectos, IPE) | 2 |
| CVM Oferta | Ofertas registradas (CSV) | 2 |
| Plataformas | BTG, XP, Genial | 3-4 |
| JinaScraper | Scraping via r.jina.ai | 3 |
| BCB | SELIC, IPCA, Focus, curva DI | Macro |

## Stack

- **Pipeline**: Python asyncio + LangGraph (9 nós)
- **Armazenamento**: SQLite (ofertas, docs, macro, scores)
- **Vetores**: Qdrant + BERTimbau 1024d (3 coleções)
- **GraphRAG**: Grafo de conhecimento (emissores, ofertas, coordenadores)
- **LLM**: Groq Llama 3.3 70B (extração de prospectos, chat)
- **Scoring**: 7 dimensões (prêmio, rating, garantia, liquidez, timing, origem, complexidade)
- **ML**: XGBoost (R²=0.944), Ridge (R²=0.959), anomalias
- **API**: FastAPI (ofertas, evidencias, qualidade, GraphRAG e competitivo)
- **Dashboard**: Streamlit (cockpit, score, curva, comparacao, qualidade e chat)
- **CI/CD**: GitHub Actions

## Uso

```bash
python main.py                  # coleta + análise (últimos 7 dias)
python main.py --dias 30        # coleta mensal
python main.py --demo           # demo determinística de FIIs (sem rede externa)
python main.py --apenas-macro   # só dados macro
python main.py --treinar-ml     # treinar modelos ML
python main.py --chat           # modo conversacional
```

## Testes

```bash
pytest -q
$env:RUN_LIVE_TESTS="1"; pytest -q -m live
```

Por padrao, a suite roda offline/fixture. Os testes `live` validam fontes externas reais e precisam ser habilitados explicitamente.

## Endpoints da API

| Rota | Descrição |
|------|-----------|
| `GET /ofertas` | Listar ofertas (filtro: produto, emissor, score) |
| `GET /ofertas/{codigo}` | Detalhe da oferta |
| `GET /ofertas/{codigo}/360` | Visao completa com score, documentos e evidencias |
| `GET /ofertas/{codigo}/evidencias` | Evidencias auditaveis por campo extraido |
| `GET /ofertas/{codigo}/briefing` | Briefing executivo com recomendacao, riscos e proximas acoes |
| `GET /qualidade/ofertas` | Completude, lacunas e evidencias por oferta |
| `GET /stats` | Estatísticas (total, score médio) |
| `GET /macro` | Dados macroeconômicos |
| `POST /match` | Matching por perfil de investidor |
| `POST /ml/treinar` | Treinar XGBoost + Ridge + anomalias |
| `POST /graphrag/query` | Busca no grafo de conhecimento |
| `GET /competitivo/*` | Análise competitiva (coverage, gaps, share, pricing) |

## Demo FII Offline

Para apresentação sem depender de ANBIMA, Playwright, Hugging Face ou rede externa:

```bash
python main.py --demo --sem-pdfs
streamlit run streamlit_app.py
```

O modo demo carrega cinco ofertas FII com DY, P/VP, patrimônio, preço de oferta, preço de tela, liquidez e evidências sintéticas marcadas como `demo`.

## Indicadores FII

O pipeline consulta fontes reais para enriquecer FIIs:

- B3: lista de FIIs listados (`https://sistemaswebb3-listados.b3.com.br/fundsListedPage/FII`)
- CVM Dados Abertos: `fie-medidas`, `fii-doc-inf_mensal` e `adm_fii-cad`
- Fundamentus gratuito: `https://www.fundamentus.com.br/detalhes.php?interface=mobile&papel=TICKER` para DY, P/VP, preco, patrimonio e segmento

O enriquecimento registra `fonte_indicadores_fii` e `fontes_indicadores_fii` no metadata de cada oferta, permitindo auditar a origem de cada campo. O projeto nao estima nem aproxima dados financeiros: campos entram quando sao observados em fonte identificada ou em arquivo local explicitamente validado pelo time. Quando uma fonte gratuita nao fornece um campo, o sistema deixa a lacuna em aberto em vez de inventar valor. Como B3/CVM abertas nao entregam todos os indicadores calculados prontos por ticker, `FII_INDICADORES_PATH` existe apenas para o time informar explicitamente um arquivo local validado. Configure um arquivo `.html` ou `.csv` com colunas como ticker/papel, segmento, dividend yield, P/VP, patrimonio, liquidez diaria, cotacao e fonte. A entrega inclui `data/indicadores_fii.example.csv` somente como exemplo/demo de formato, nao como fallback padrao:

```env
FII_INDICADORES_PATH=
```

Para usar um arquivo local em producao, preencha `FII_INDICADORES_PATH` explicitamente com uma exportacao validada pelo time, preferencialmente de base contratada ou interna que consolide dados oficiais de B3/CVM e indicadores calculados.

## Scheduler

```bash
python scripts/agendar_coleta.py
```

Agenda coleta diária às 08:00 (Windows Task Scheduler).

## Configuração

Copie `.env.example` para `.env` e configure:

- `GROQ_API_KEY` (obrigatório)
- `ANBIMA_CLIENT_ID` / `ANBIMA_CLIENT_SECRET` (opcional)
- `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` (opcional)
- `FII_INDICADORES_PATH` (opcional, HTML/CSV local para enriquecer FIIs)

## Documentação

- [Arquitetura](docs/ARCHITECTURE.md)
- [Pipeline](docs/PIPELINE.md)
- [API](docs/API.md)
- [Agentes](docs/AGENTS.md)
- [Demo](docs/DEMO.md)
- [Entrega](docs/ENTREGA.md)

## Licença

Proprietário — BTG Pactual
