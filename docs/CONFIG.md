# Configuracao - BTG Intelligence

## Variaveis de Ambiente

Arquivo: `.env` (copiado de `.env.example`)

### API
| Variavel | Padrao | Descricao |
|----------|--------|-----------|
| `API_AUTH_DISABLED` | `false` | Desabilita autenticacao Bearer (use `true` em dev) |
| `API_KEYS` | auto-gerada | Chaves de API (separadas por virgula) |
| `ENV` | `development` | Ambiente (`development`, `production`) |
| `CORS_ORIGINS` | `*` | Origens permitidas para CORS |
| `HOST` | `127.0.0.1` | Host do servidor |
| `PORT` | `8000` | Porta do servidor |

### Banco de Dados
| Variavel | Padrao | Descricao |
|----------|--------|-----------|
| `DATABASE_URL` | `sqlite:///data/btg_intelligence.db` | URL de conexao |
| `DB_RETENTION_DAYS` | `90` | Dias de retencao de dados |

### Pipeline e Coleta
| Variavel | Padrao | Descricao |
|----------|--------|-----------|
| `COLETA_INTERVALO_MINUTOS` | `360` | Intervalo entre execucoes do scheduler automatico |
| `COLETA_MAX_AGE_HOURS` | `6` | Idade maxima aceitavel da ultima coleta antes de agendar recuperacao imediata |
| `COLETA_STARTUP_CATCHUP` | `true` | Agenda coleta imediata na inicializacao quando os dados estiverem velhos ou sem historico |
| `DEMO_MODE` | `false` | Modo demonstracao com dados mockados |

### API Keys Externas
| Variavel | Descricao |
|----------|-----------|
| `GROQ_API_KEY` | API key do Groq (LLM para extracao e agente) |
| `JINA_API_KEY` | API key do Jina AI (scraper) |
| `BRAPI_TOKEN` | Token da BRAPI (cotacoes) |
| `YOUR_API_KEY` | API key do BrasilAPI (CNPJ) |

### Notificacoes
| Variavel | Descricao |
|----------|-----------|
| `TELEGRAM_BOT_TOKEN` | Token do bot Telegram |
| `TELEGRAM_CHAT_ID` | Chat ID do Telegram |
| `SLACK_WEBHOOK_URL` | Webhook URL do Slack |
| `WHATSAPP_TOKEN` | Token da Meta Cloud API |
| `WHATSAPP_PHONE_NUMBER_ID` | ID do numero WhatsApp |
| `WHATSAPP_TO` | Destinatario padrao WhatsApp |
| `WEBHOOK_URL` | URL de webhook generico |

### Qdrant (Vector Store)
| Variavel | Descricao |
|----------|-----------|
| `QDRANT_URL` | URL do servidor Qdrant (opcional - usa local se vazio) |
| `QDRANT_API_KEY` | API key do Qdrant Cloud |
| `QDRANT_COLLECTION` | Nome da colecao (padrao: `ofertas`) |
| `EMBEDDING_MODEL` | Modelo sentence-transformers (padrao: `all-MiniLM-L6-v2`) |

### Sentry (Monitoramento)
| Variavel | Descricao |
|----------|-----------|
| `SENTRY_DSN` | DSN do Sentry para logging de erros |

### Score
| Variavel | Descricao |
|----------|-----------|
| `SCORE_PESO_PREMIO` | Peso do premio sobre curva (padrao: `0.20`) |
| `SCORE_PESO_RATING` | Peso do rating (padrao: `0.15`) |
| `SCORE_PESO_GARANTIA` | Peso da garantia (padrao: `0.12`) |
| `SCORE_PESO_LIQUIDEZ` | Peso da liquidez (padrao: `0.10`) |
| `SCORE_PESO_LASTRO` | Peso do lastro (padrao: `0.10`) |
| `SCORE_PESO_ISSUER` | Peso da presenca do emissor (padrao: `0.08`) |
| `SCORE_PESO_TIMING` | Peso do timing (padrao: `0.08`) |
| `SCORE_PESO_ORIGEM` | Peso da origem (padrao: `0.06`) |
| `SCORE_PESO_COMPLEXIDADE` | Peso da complexidade (padrao: `0.05`) |
| `SCORE_PESO_PRAZO_RESERVA` | Peso do prazo de reserva (padrao: `0.03`) |
| `SCORE_PESO_DURATION` | Peso da duration (padrao: `0.02`) |
| `SCORE_PESO_CONFIANCA` | Peso da confianca (padrao: `0.01`) |

### Logging
| Variavel | Descricao |
|----------|-----------|
| `LOG_LEVEL` | Nivel de logging (padrao: `INFO`) |
| `LOG_FILE` | Caminho do arquivo de log (padrao: `logs/btg_intelligence.log`) |
