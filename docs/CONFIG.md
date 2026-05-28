# Configuracao - BTG Intelligence

Arquivo base: `.env.example`. Copie para `.env` e preencha somente as credenciais e caminhos necessarios.

```powershell
Copy-Item .env.example .env
```

## API

| Variavel | Padrao sugerido | Descricao |
|---|---|---|
| `ENV` | `development` | Ambiente de execucao |
| `API_AUTH_DISABLED` | `true` em dev | Desabilita Bearer auth fora de producao |
| `API_KEYS` | `dev-local-key` | Chaves aceitas quando auth esta ativa, separadas por virgula |
| `CORS_ORIGINS` | localhost Vite | Origens aceitas pela API |

Em producao, use `ENV=production`, `API_AUTH_DISABLED=false` e defina `API_KEYS`.

## Banco e Armazenamento

| Variavel | Padrao | Descricao |
|---|---|---|
| `DATABASE_URL` | vazio | Quando vazio, usa SQLite local em `SQLITE_PATH` |
| `SQLITE_PATH` | `data/btg_intelligence.db` | Arquivo SQLite local |
| `PDF_STORAGE_PATH` | `data/pdfs` | PDFs baixados |
| `QDRANT_PATH` | `data/qdrant` | Persistencia local do vector store |
| `DB_ECHO` | `false` | Log SQL detalhado |
| `DB_POOL_PRE_PING` | `true` | Verificacao de conexao pelo SQLAlchemy |

## Pipeline

| Variavel | Padrao | Descricao |
|---|---|---|
| `SCORE_THRESHOLD` | `65` | Corte de score para alertas |
| `DATE_LOOKBACK_DAYS` | `30` | Janela padrao de coleta |
| `COLETA_INTERVALO_MINUTOS` | `360` | Intervalo do scheduler |
| `COLETA_MAX_AGE_HOURS` | `6` | Idade maxima antes de catch-up |
| `COLETA_STARTUP_CATCHUP` | `true` | Agenda coleta ao iniciar se dados estiverem velhos |

## Timeouts

| Variavel | Padrao |
|---|---|
| `REQUEST_TIMEOUT` | `60` |
| `HTTP_MAX_RETRIES` | `3` |
| `HTTP_BACKOFF_BASE` | `2` |
| `BCB_TIMEOUT` | `15` |
| `CVM_TIMEOUT` | `60` |
| `CNPJ_TIMEOUT` | `20` |
| `ANBIMA_TIMEOUT` | `30` |
| `ANBIMA_TOKEN_TIMEOUT` | `15` |
| `FUNDAMENTUS_TIMEOUT` | `20` |

## Credenciais Externas

| Variavel | Uso |
|---|---|
| `GROQ_API_KEY` | Extracao/sintese/GraphRAG com LLM |
| `ANTHROPIC_API_KEY` | Alternativa de LLM, quando aplicavel |
| `ANBIMA_CLIENT_ID` / `ANBIMA_CLIENT_SECRET` | OAuth ANBIMA |
| `ANBIMA_ACCESS_TOKEN` / `ANBIMA_API_KEY` | Token direto ANBIMA |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | Alertas Telegram |
| `SLACK_BOT_TOKEN` | Alertas Slack |
| `WEBHOOK_URL` | Webhook generico |
| `WHATSAPP_PHONE_NUMBER_ID` / `WHATSAPP_ACCESS_TOKEN` / `WHATSAPP_APP_SECRET` / `WHATSAPP_WEBHOOK_VERIFY_TOKEN` | WhatsApp Cloud API |

## Fontes e URLs

| Variavel | Padrao |
|---|---|
| `ANBIMA_BASE_URL` | `https://api.anbima.com.br` |
| `CVM_BASE_URL` | `https://dados.cvm.gov.br` |
| `BCB_BASE_URL` | `https://api.bcb.gov.br` |
| `BCB_OLINDA_URL` | URL OData Focus |
| `BRASILAPI_BASE_URL` | `https://brasilapi.com.br/api` |
| `B3_FUNDS_LISTED_URL` | Pagina B3 de FIIs listados |
| `FUNDAMENTUS_BASE_URL` | `https://www.fundamentus.com.br` |
| `FII_INDICADORES_PATH` | Arquivo local opcional de indicadores FII |
| `YF_BR_SUFFIX` | `.SA` |

## Frontend

| Variavel | Descricao |
|---|---|
| `VITE_API_BASE_URL` | Base da API para Vite, normalmente `/api` |
| `VITE_API_KEY` | Opcional; o frontend local normalmente usa `API_AUTH_DISABLED=true` |

## Comportamento de Falhas Externas

- ANBIMA 403: credencial sem permissao para recurso; a pipeline segue com lista vazia.
- Tesouro/ANBIMA secundario 404: fonte indisponivel; retorna lista vazia.
- BCB SGS incompleto: fallback por serie individual.
- Playwright timeout em plataformas: fonte fica vazia; Jina segue em paralelo.

Esses eventos devem ser tratados como degradacao de fonte, nao como falha fatal da aplicacao.
