# Pipeline - BTG Intelligence

## Visao Geral

O pipeline usa LangGraph para executar 9 etapas em sequencia. Cada etapa recebe e retorna `PipelineState`, permitindo coleta, extracao, persistencia, analise, indexacao, alertas e sintese em uma unica execucao auditavel.

```text
coletar -> extrair -> persistir -> analisar -> persistir_scores -> graphrag -> detectar -> alertar -> sintetizar
```

## 1. Coletar

`nodes/coletar.py` chama `CollectionPipeline.run()` e depois busca curvas ANBIMA separadamente para normalizacao.

Fontes principais:

- CVM: IPE/documentos, ofertas CVM, CVM SRE, cadastro FII e DFP de emissores.
- ANBIMA: titulos privados e curvas quando a credencial tem permissao.
- BCB: SGS, Focus, curva DI sintetica e indicadores macro.
- Tesouro Transparente: curva/precos com descoberta de recurso via CKAN.
- Plataformas e web: BTG, XP, Genial e Jina.
- Complementares: securitizadoras, RI de emissores, agencias de rating.
- FIIs: CVM/B3/Fundamentus/Yahoo Finance, usando tickers reais observados nas ofertas.
- Cadastro: BrasilAPI para CNPJ publico.

Retorno: `ofertas`, `documentos`, `macro`, `curvas` e `relatorio_expansao`.

## Enriquecimentos de Coleta

Apos consolidar e deduplicar ofertas, a pipeline executa enriquecimentos em ordem:

1. Normalizacao de produtos.
2. Cadastro CVM de FIIs.
3. Cadastro publico de CNPJs.
4. CVM DFP por CNPJ do emissor, anexado em `metadata.dados_extras.cvm_dfp`.
5. Indicadores FII por ticker real: B3/CVM/Fundamentus e Yahoo Finance.

Esses enriquecimentos nao criam ofertas novas. Eles preenchem metadados, fontes de campos e contagens em `relatorio_expansao.enriquecimentos`.

## 2. Extrair

Processa PDFs baixados e extrai campos estruturados:

- baixa prospectos/documentos;
- extrai texto com bibliotecas de PDF;
- identifica termos economicos com LLM quando configurado;
- valida consistencia e confianca;
- registra evidencias por campo.

## 3. Persistir

Salva no SQLite:

- ofertas deduplicadas por codigo/ISIN ou match conservador;
- documentos e evidencias;
- macro diaria;
- indicadores FII em `fundamentus_fii`;
- metadados DFP em `ofertas.metadata_json`.

Tambem roda reconciliacao de campos extraidos e calculos derivados no banco.

## 4. Analisar

Normaliza e pontua ofertas:

- calcula campos derivados;
- normaliza taxas CDI, IPCA e PRE;
- calcula spread contra curva;
- executa score de atratividade e confianca;
- clusteriza ofertas comparaveis.

## 5. Persistir Scores

Cria `ScoreLog`, atualiza `ofertas`, gera complementos universais e recalcula derivados com o macro mais recente.

## 6. GraphRAG

Indexa ofertas no Qdrant quando configurado, atualiza o grafo de conhecimento e habilita consultas semanticas.

## 7. Detectar

Busca sinais pre-publicos em fontes complementares, como securitizadoras, RI e comunicados.

## 8. Alertar

Envia alertas por canais configurados: Telegram, Slack, WhatsApp e webhook generico.

## 9. Sintetizar

Gera resumo da execucao com volumes, scores, erros, fontes e principais sinais.

## Resiliencia Esperada

- ANBIMA 403: credencial sem permissao; retorna vazio e segue.
- BCB SGS incompleto: tenta series individualmente.
- Tesouro/ANBIMA secundario 404: retorna lista vazia.
- Plataformas com timeout: retorna vazio; Jina continua como fallback.
- Fontes complementares indisponiveis: registram warning e nao abortam o ciclo.

## Validacao

```powershell
pytest -q tests\test_pipeline_stabilization.py tests\test_api.py tests\test_pipeline.py tests\test_collectors.py
```

Execucao manual:

```powershell
Invoke-RestMethod -Method Post "http://127.0.0.1:8000/pipeline/run?force=true"
Invoke-RestMethod "http://127.0.0.1:8000/pipeline/historico?limite=20"
```
