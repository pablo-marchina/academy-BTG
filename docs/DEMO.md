# BTG Intelligence — Demonstração em 5 Minutos

## Pré-requisitos

```bash
pip install -r requirements.txt
cp .env.example .env
# Edite .env com GROQ_API_KEY
```

## Passo 1: Executar Pipeline

### Opção recomendada para banca/demo offline

```bash
python main.py --demo --sem-pdfs
```

Este modo não depende de rede externa e carrega uma carteira demonstrativa de FIIs com DY, P/VP, patrimônio, preço de oferta, preço de tela, liquidez, score FII e evidências demo por campo.

### Opção conectada às fontes reais

```bash
python main.py --dias 7
```

O pipeline:
- Coleta ofertas de ANBIMA, CVM, BCB e plataformas (últimos 7 dias)
- Extrai campos de prospectos PDF
- Calcula scores (7 dimensões)
- Indexa no GraphRAG + Qdrant
- Gera resumo

**Esperado:** "Pipeline concluído: X ofertas analisadas."

## Passo 2: Iniciar API

```bash
uvicorn src.api.app:app --reload --port 8000
```

**Testar:**
```bash
curl http://localhost:8000/health
# {"status":"ok","version":"0.6.0","database":"healthy"}
```

## Passo 3: Consultar Ofertas

```bash
curl "http://localhost:8000/ofertas?limite=5" \
  -H "Authorization: Bearer $API_KEY"
```

## Passo 4: Dashboard

```bash
streamlit run streamlit_app.py
```

Abra `http://localhost:8501` e explore:
- **📋 Ofertas** — tabela com scores e spreads
- **🎯 Scoreboard** — distribuição e top 10
- **📈 Curva** — ofertas vs curva DI ANBIMA
- **🔬 Comparar** — radar chart multidimensional
- **🧾 Qualidade** — completude, lacunas e evidências por oferta
- **💬 Chat** — pergunte ao assistente

## Passo 5: Assistente

No dashboard, aba Chat, pergunte:
- "Resumo do mercado de ofertas"
- "Quais ofertas o BTG coordenou?"
- "Melhores ofertas com rating AAA"

## Passo 6: ML

```bash
# Treinar modelos
curl -X POST "http://localhost:8000/ml/treinar" \
  -H "Authorization: Bearer $API_KEY"

# Verificar drift
curl "http://localhost:8000/ml/drift" \
  -H "Authorization: Bearer $API_KEY"
```

## Evidências

```bash
curl "http://localhost:8000/ofertas/DEMO-BTLG11-13/evidencias" \
  -H "Authorization: Bearer $API_KEY"
```

## Qualidade

```bash
curl "http://localhost:8000/qualidade/ofertas?produto=fii" \
  -H "Authorization: Bearer $API_KEY"
```

## Passo 7: Competitivo

```bash
# Market share dos distribuidores
curl "http://localhost:8000/competitivo/share" \
  -H "Authorization: Bearer $API_KEY"

# Gaps de cobertura
curl "http://localhost:8000/competitivo/gaps" \
  -H "Authorization: Bearer $API_KEY"
```
