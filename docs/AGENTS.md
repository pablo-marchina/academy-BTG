# Agente e GraphRAG - BTG Intelligence

## Visao Geral

O sistema possui dois agentes conversacionais:

1. **Agente ReAct** (`src/agents/reagente.py`) - Agente principal baseado em LangGraph com ferramentas para consultar ofertas, relacionamentos, similaridade semantica e contexto de mercado.
2. **GraphRAG Query** (`src/vectorstore/graphrag.py`) - Consulta direta ao grafo de conhecimento indexado no Qdrant.

## Agente ReAct

Implementado em `src/agents/reagente.py`, usa LangGraph + Groq com estado conversacional.

### Ferramentas Disponiveis (`src/agents/tools_graphrag.py`)

| Ferramenta | Descricao |
|------------|-----------|
| `graph_query` | Consulta o grafo de relacionamentos (emissores, coordenadores, ofertas) |
| `market_overview` | Resumo do mercado de ofertas primarias |
| `search_ofertas` | Busca textual por ofertas (codigo, emissor, produto, ISIN) |
| `compare_ofertas` | Compara duas ou mais ofertas lado a lado |
| `get_offer_detail` | Detalhes completos de uma oferta (360) |
| `get_coordenador_info` | Informacoes sobre um coordenador especifico |
| `offer_timeline` | Linha do tempo de ofertas de um emissor |
| `semantic_similarity` | Busca semantica por similaridade no Qdrant |

### Fluxo Reflexivo (`src/agents/reflexivo.py`)

Quando a extracao de um documento tem baixa confianca (< 0.6), o fluxo reflexivo tenta uma nova extracao com:
- Prompt mais especifico
- Foco nos campos com baixa confianca
- Contexto adicional (ex.: tipo de produto, emissor)

### Reconciliacao (`src/agents/reconciliacao.py`)

Quando multiplas fontes fornecem dados para a mesma oferta, o reconcilador:
1. Agrupa candidatos por campo
2. Ordena por rank da fonte
3. Seleciona o valor com maior confianca
4. Registra candidatos descartados para auditoria

## Como Usar

### Frontend
Acesse a aba **Chat** no dashboard React e envie perguntas em portugues.

### CLI
```bash
python main.py --chat
```

### API Local
```bash
curl -X POST "http://127.0.0.1:8000/graphrag/query" \
  -H "Content-Type: application/json" \
  -d '{"query":"quais ofertas o BTG coordenou com rating AAA?"}'
```

## Exemplos de Perguntas

- "Quais ofertas o BTG coordenou?"
- "Quem sao os coordenadores da Petrobras?"
- "Encontre ofertas similares a debentures de energia."
- "Resumo do mercado de ofertas primarias."
- "Compare as ofertas da XP com as do BTG."
- "Quais ofertas tem score acima de 70?"
- "Mostre as ofertas do segmento de energia."

## Estrutura Relacionada

- `src/agents/`: grafo (`gestor.py`), estado (`state.py`), nos (`nodes/`), reagente (`reagente.py`), ferramentas (`tools_graphrag.py`), reflexivo (`reflexivo.py`), reconciliacao (`reconciliacao.py`)
- `src/vectorstore/`: integracao Qdrant (`qdrant_store.py`), GraphRAG (`graphrag.py`)
- `src/api/app.py`: endpoint `/graphrag/query`
- `frontend/src/App.tsx`: tela de chat (componente `ChatPanel`)
