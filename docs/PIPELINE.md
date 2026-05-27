# Pipeline

O pipeline usa LangGraph para executar coleta, extracao, persistencia, analise, indexacao e alertas.

```text
coletar -> extrair -> persistir -> analisar -> persistir_scores -> graphrag -> detectar -> alertar -> sintetizar
```

## 1. Coletar

Executa coletores de CVM, BCB, ANBIMA, Tesouro, plataformas, securitizadoras, RI, noticias e fontes complementares. A coleta respeita calendario B3 quando configurado.

## 2. Extrair

Processa prospectos e documentos, priorizando campos essenciais da oferta. Quando a confianca e baixa, o fluxo reflexivo tenta nova extracao com prompt mais especifico.

## 3. Persistir

Salva dados brutos, documentos, indicadores macro e ofertas normalizadas no banco local.

## 4. Analisar

Normaliza taxas, calcula spreads, aplica regras de score, identifica clusters, anomalias e lacunas de dados.

## 5. Persistir scores

Atualiza ofertas com score total, confianca, decomposicao, spreads e metricas derivadas.

## 6. GraphRAG

Indexa ofertas e relacionamentos para busca semantica e perguntas em linguagem natural.

## 7. Detectar e alertar

Procura sinais pre-publicos e gera alertas por canais configurados quando houver oportunidades relevantes.

## 8. Sintetizar

Gera resumo da execucao com total de ofertas, erros, scores e principais eventos.

## Validacao

Use os testes de pipeline e API antes da entrega:

```powershell
pytest -q tests\test_pipeline.py tests\test_api.py
```
