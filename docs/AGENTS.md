# BTG Intelligence — Assistente de Mercado

## O Agente ReAct

O assistente usa LangGraph ReAct agent com Groq Llama 3.3 70B e 8
ferramentas especializadas:

| Ferramenta | Função | Quando usar |
|-----------|--------|-------------|
| `resumo_mercado_cvm` | Dados agregados CVM | "resumo do mercado" |
| `buscar_ofertas_cvm` | Filtrar ofertas CVM | "ofertas da XP em 2025" |
| `graph_query` | Grafo de relacionamentos | "quem coordena a Petrobras?" |
| `semantic_search` | Busca por similaridade | "encontre ofertas como..." |
| `market_overview` | Resumo via GraphRAG | "panorama do mercado" |
| `similar_offerings` | Contexto geral | "me fale sobre o mercado" |
| `carteira_recomendada_xp` | Carteira XP maio/2026 | "o que a XP recomenda?" |
| `investimentos_meelion` | Comparador Meelion | "investimentos disponíveis" |

## Como usar

### Via Dashboard (Streamlit)

Acesse a aba **💬 Chat** no dashboard e digite sua pergunta em
português.

### Via CLI

```bash
python main.py --chat
```

### Via API

```bash
curl -X POST -H "Authorization: Bearer $KEY" \
  -H "Content-Type: application/json" \
  -d '{"query":"quais ofertas o BTG coordenou com rating AAA?"}' \
  "http://localhost:8000/graphrag/query"
```

## Exemplos de Perguntas

### Relacionamentos (usa GraphRAG)
- "Quais ofertas o BTG coordenou?"
- "Quem são os coordenadores da Petrobras?"
- "Qual a relação entre Eneva e XP?"

### Similaridade (usa Qdrant)
- "Encontre ofertas similares a debêntures de energia"
- "Ofertas de CDB com rating alto"

### Mercado (usa CVM)
- "Resumo do mercado de ofertas primárias"
- "Quantas debêntures foram registradas em 2025?"

### Comparação
- "Compare as ofertas da XP com as do BTG"
- "Qual distribuidor tem mais ofertas de CRI?"

## Funcionamento Interno

1. Agente recebe pergunta em linguagem natural
2. Decide qual(is) ferramenta(s) consultar
3. Executa a ferramenta e processa resultado
4. Formata resposta em português claro
5. Se necessário, consulta múltiplas ferramentas
