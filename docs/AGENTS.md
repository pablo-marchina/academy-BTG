# Agente e GraphRAG

## Visao geral

O assistente usa LangGraph/ReAct com ferramentas para consultar ofertas, grafo de relacionamentos, similaridade semantica, contexto de mercado e fontes complementares.

## Como usar

### Frontend

Acesse a aba Chat no dashboard React e envie perguntas em portugues.

### CLI

```bash
python main.py --chat
```

### API local

```bash
curl -X POST "http://127.0.0.1:8000/graphrag/query" \
  -H "Content-Type: application/json" \
  -d '{"query":"quais ofertas o BTG coordenou com rating AAA?"}'
```

## Exemplos

- "Quais ofertas o BTG coordenou?"
- "Quem sao os coordenadores da Petrobras?"
- "Encontre ofertas similares a debentures de energia."
- "Resumo do mercado de ofertas primarias."
- "Compare as ofertas da XP com as do BTG."

## Estrutura relacionada

- `src/agents/`: grafo, estado e ferramentas.
- `src/vectorstore/`: integracao Qdrant/GraphRAG.
- `src/api/app.py`: endpoint `/graphrag/query`.
- `frontend/src/App.tsx`: tela de chat.

## Regras de desenvolvimento

- Preserve funcoes em `snake_case` e classes em `PascalCase`.
- Use testes com mocks para fontes externas.
- Nao grave chaves ou tokens em codigo.
- Rode `pytest -q` para validar alteracoes de backend.
