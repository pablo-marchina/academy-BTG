# Pipeline - BTG Intelligence

## Visao Geral

O pipeline usa LangGraph para executar 9 etapas em sequencia. Cada etapa e um no do grafo, implementado como funcao pura que recebe e retorna `PipelineState`.

## Fluxo

```
coletar -> extrair -> persistir -> analisar -> persistir_scores -> graphrag -> detectar -> alertar -> sintetizar
```

---

## 1. Coletar (`nodes/coletar.py`)

**O que faz**: Executa ~30 coletores em paralelo via `asyncio.gather`.

**Coletores principais**:
- **CVM**: ofertas (Res. 160), SRE, DFP, IPE, cadastro FII
- **BCB**: SELIC, IPCA, IGP-M, Focus, curva DI, Olinda
- **ANBIMA**: debentures, CRI, CRA, FII, FIP, mercado secundario
- **Tesouro Transparente**: curva de juros
- **BRAPI**: cotacoes e indicadores
- **Fundamentus**: FIIs (dividend yield, P/VP, vacancia)
- **Plataformas**: BTG, XP, Genial
- **Jina Scraper**: scraping de paginas web
- **Securitizadoras**: dados de securitizacao
- **Relações com Investidores**: comunicados de empressas
- **Agencias de Rating**: notas de credito
- **RSS News**: noticias do mercado
- **Yahoo Finance**: dados de mercado
- **CNPJ Publico**: enriquecimento cadastral (BrasilAPI)

**Retorna**: `(List[RawOffer], List[RawDocument], MacroContext)`

---

## 2. Extrair (`nodes/extrair.py`)

**O que faz**: Processa documentos PDF para extrair campos estruturados.

**Sub-etapas**:
1. Baixar PDFs de prospectos
2. Extrair texto (PyMuPDF / pdfplumber)
3. Extrair termos economicos via LLM (Groq)
4. Validar extracao (consistencia, confianca)
5. Fluxo reflexivo: se confianca baixa, re-extrair com prompt mais especifico

**Schema de extracao**: 56 campos (taxa, spread, prazo, lastro, rating, covenants, coordenadores, volume, garantias, etc.)

---

## 3. Persistir (`nodes/persistir.py`)

**O que faz**: Salva dados no SQLite.

**Operacoes**:
1. Inicializa banco (`init_db()`)
2. Para cada oferta: deduplica por codigo/ISIN, cria ou atualiza registro
3. Persiste documentos, evidencias e dados macro
4. Reconciliacao de extracoes (mesma oferta de fontes diferentes)
5. Enriquecimento FII (cadastro CVM + Fundamentus)
6. Calculo de campos derivados no banco

---

## 4. Analisar (`nodes/analisar.py`)

**O que faz**: Normaliza, pontua e agrupa ofertas.

**Operacoes**:
1. Campos derivados (`derivar_oferta_dict`)
2. Normalizacao de taxas (CDI, IPCA, PRE)
3. Calculo de spread vs curva DI
4. Score engine (12 criterios com pesos)
5. Clusterizacao (K-means, eps=0.6, min_samples=2)

---

## 5. Persistir Scores (`nodes/persistir_scores.py`)

**O que faz**: Salva scores no banco e gera complementos.

**Operacoes**:
1. Cria `ScoreLog` para cada oferta
2. Atualiza campos na tabela `ofertas`
3. Gera complementos universais (preenche lacunas)
4. Resumo dos complementos gerados

---

## 6. GraphRAG Index (`nodes/graphrag_index.py`)

**O que faz**: Indexa ofertas no Qdrant para busca semantica.

**Operacoes**:
1. Indexa ofertas em batch no Qdrant
2. Carrega/recarrega o grafo de conhecimento
3. Gera resumo de mercado

---

## 7. Detectar (`nodes/detectar.py`)

**O que faz**: Busca sinais pre-publicos de ofertas.

**Operacoes**:
1. Coleta dados de Securitizadoras
2. Coleta dados de Relacoes com Investidores
3. Identifica potenciais novas ofertas antes do registro CVM

---

## 8. Alertar (`nodes/alertar.py`)

**O que faz**: Envia notificacoes multicanal.

**Canais**:
- Telegram (`notifiers/telegram.py`)
- Slack (`notifiers/slack.py`)
- WhatsApp (`notifiers/whatsapp.py`) - Meta Cloud API
- Webhook generico (`notifiers/webhook.py`)

**Dispara**: Top 5 ofertas com score > 65, alertas competitivos, anomalias detectadas.

---

## 9. Sintetizar (`nodes/sintetizar.py`)

**O que faz**: Gera resumo textual da execucao.

**Conteudo do resumo**:
- Total de ofertas coletadas
- Novas ofertas vs atualizadas
- Scores medios por produto
- Erros e warnings
- Principais eventos detectados

---

## Validacao

```powershell
pytest -q tests\test_pipeline.py tests\test_api.py
```
