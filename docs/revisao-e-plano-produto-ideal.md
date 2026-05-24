# Revisao e Plano do Produto Ideal - BTG Intelligence

Data da revisao: 2026-05-24

## Sumario executivo

O projeto atual evoluiu bastante alem do exemplo inicial `ligaai-aula01`: saiu de um agente demonstrativo com poucas ferramentas para um sistema com pipeline LangGraph, coletores, extracao de PDFs, API, dashboard, scoring, GraphRAG, Qdrant, alertas e testes. A ambicao tecnica e alta e a arquitetura cobre muitos blocos que fazem sentido para uma solucao profissional.

O principal problema e que a implementacao ficou mais ampla do que validada. As referencias do BTG pedem, antes de tudo, uma plataforma confiavel para descobrir ofertas primarias, ler documentos oficiais, comparar com benchmarks e explicar por que uma oferta e relevante para distribuicao. O codigo atual tem bons blocos, mas ainda nao fecha esse ciclo de ponta a ponta com rastreabilidade: a extracao de prospectos nao vira uma oferta canonica auditavel, o GraphRAG e mais um grafo simples do que um RAG com evidencias, o score e heuristico e incompleto para FIIs, e a rodada completa de testes falha no pipeline real.

O caminho para o melhor projeto possivel nao deve ser apenas "corrigir bugs". O produto ideal deve ser uma plataforma de inteligencia de ofertas primarias: um feed unificado, com documentos oficiais, extracao com evidencias por pagina, modelo canonico de oferta/serie/fundo/emissor, benchmarks ANBIMA/B3/BCB, score explicavel, comparaveis historicos, alertas e dashboard operacional para analistas do BTG.

## Metodologia

Foram analisados:

- Referencias em `docs/referencias`: `TAPI - BTG.pdf`, `btg-informacoes-projeto.txt`, `comparacao-ativos-btg.txt`, `kickoff-transcricao.txt`.
- Exemplo inicial em `docs/referencias/ligaai-aula01`.
- Documentacao atual em `README.md`, `docs/ARCHITECTURE.md`, `docs/PIPELINE.md`, `docs/API.md`, `docs/AGENTS.md`, `docs/DEMO.md`.
- Codigo em `src/`, `main.py`, `streamlit_app.py` e testes em `tests/`.
- Pesquisa externa de benchmark de produto:
  - [New Issue IQ](https://www.newissueiq.com/)
  - [Origin Markets](https://www.originmarkets.com/)
  - [Covalent Capital](https://www.covacap.com/)
  - [BondWave](https://bondwave.com/)
  - [ICE Fixed Income Analytics](https://www.ice.com/data-analytics)
  - [Overbond](https://overbond.com/)
  - [CVM Ofertas Publicas](https://dados.cvm.gov.br/dataset/distrpubl)
  - [ANBIMA Data](https://data.anbima.com.br/)
  - [ANBIMA CRI/CRA API](https://developers.anbima.com.br/pt/documentacao/precos-indices/apis-de-precos/cri-cra/)
  - [B3 FIIs](https://www.b3.com.br/pt_br/produtos-e-servicos/negociacao/renda-variavel/fundos-de-investimento-imobiliario-fii.htm)
  - [Audentum](https://www.audentum.io/)
  - [Structora](https://structora.ai/)
  - [TextMine](https://textmine.com/)

## Parte 1 - Analise das referencias

### `TAPI - BTG.pdf`

O PDF define o projeto como um agente inteligente para capturar, consolidar e analisar ofertas primarias de multiplas instituicoes financeiras. O foco declarado e identificar padroes, discrepancias e oportunidades relativas entre taxas ofertadas, contextualizando variacoes com indicadores macroeconomicos, eventos politicos e noticias relevantes.

Requisitos extraidos:

- Automatizar coleta em diferentes plataformas e fontes publicas.
- Estruturar e padronizar informacoes para comparacao.
- Identificar diferencas relevantes entre ativos similares.
- Correlacionar variacoes com fatores macroeconomicos e eventos recentes.
- Gerar relatorios analiticos com suporte quantitativo e interpretativo.
- Entregar interface interativa com filtros por instituicao, tipo de ativo, indexador e periodo.
- Documentar fontes, modelos, decisoes metodologicas, limitacoes e evolucoes.

Observacao importante: o PDF cita CrewAI e ChromaDB, mas o projeto atual usa LangGraph e Qdrant. Essa troca nao e necessariamente negativa; LangGraph e mais deterministico/testavel para pipeline. Mas a decisao precisa estar bem justificada no relatorio final do projeto, porque diverge do enunciado original.

### `btg-informacoes-projeto.txt`

Este e o documento mais rico em dominio. Ele deixa claro que as fontes oficiais e complementares devem ser cruzadas, porque a CVM contem quase tudo, mas tem ruido e ofertas que nao interessam para distribuicao.

Fontes esperadas:

- Corretoras/plataformas: BTG, XP, Genial.
- Oficiais: CVM, Fundos.NET, ANBIMA, B3.
- Origem antecipada: securitizadoras, coordenadores, sites de RI.
- Enriquecimento: agencias de rating, Fundamentus, Clube FII, Funds Explorer.
- Macro/curvas: ANBIMA, BCB, referencias de titulos publicos.

Campos esperados:

- Emissor, produto, indexador, taxa, duration/prazo, rating, garantia, coordenador, publico alvo, liquidez, ISIN e cronograma.
- Para CRI/CRA/debentures: lastro, garantias, estrutura, spread sobre referencia, rating, coordenadores e documentos oficiais.
- Para FIIs/FIPs: patrimonio, estrategia, dividend yield, P/VP, preco de tela, liquidez, historico de rendimento, tamanho do fundo e comparacao com IFIX/CDI/inflacao.

Ponto critico: o documento reforca que prospecto e lamina sao as fontes oficiais da oferta. Portanto, um produto excelente precisa ter biblioteca documental, extracao rastreavel e evidencias por pagina.

### `comparacao-ativos-btg.txt`

Este arquivo resume a logica de avaliacao: uma oferta deve ser comparada com seu proprio contexto temporal, nao de forma absoluta. Uma oferta boa em 2022 pode ser ruim em 2026 e vice-versa.

Criticos de comparacao:

- Tamanho da oferta.
- Lastro no mercado.
- Liquidez.
- Nivel de taxa/yield no tempo correto.
- Qualidade e recorrencia do emissor/fundo.
- Prazo de reserva.

Implicacao para o projeto: o score nao pode ser apenas "taxa alta = bom". Ele precisa separar retorno, risco, liquidez, tamanho, prazo, benchmark vigente e confianca dos dados.

### `kickoff-transcricao.txt`

A transcricao esclarece o problema operacional. O BTG precisa saber o que esta sendo ofertado fora de casa, principalmente para nao perder distribuicao de ofertas grandes/relevantes e para comparar o que faz sentido levar para a plataforma.

Principais sinais do kickoff:

- O foco e oferta primaria, nao mercado secundario como objetivo principal.
- FIIs/ofertas imobiliarias sao o melhor ponto de partida, porque sao mais publicos, listados e comparaveis.
- Credito privado e importante, mas mais complexo: CRI/CRA podem ter series, lastros e estruturas diferentes.
- O usuario final esperado e um analista/area de distribuicao, nao um investidor de varejo.
- As prioridades comerciais sao: tamanho, rentabilidade, qualidade, liquidez, fee/remuneracao de distribuicao e risco.
- A explicabilidade e essencial: o analista precisa entender por que uma oferta aparece como relevante.
- A plataforma deve ajudar a detectar ofertas grandes antes ou rapidamente, porque "nao saber" de uma grande oferta prejudica a relacao com clientes.

### `ligaai-aula01`

O exemplo inicial e didatico e menor:

- Baixa dados da CVM.
- Demonstra scraping com Playwright/Meelion.
- Extrai renda fixa com LLM/Pydantic.
- Cria agente LangGraph ReAct com quatro ferramentas.
- Planeja memoria, ChromaDB e Streamlit como evolucoes.

Comparacao com o projeto atual:

- Evoluiu bem em arquitetura: pipeline multi-no, API, dashboard, banco, score, Qdrant, GraphRAG e testes.
- Perdeu um pouco de clareza de MVP: o exemplo era demonstravel e autocontido; o projeto atual depende de varias fontes externas, credenciais e downloads, deixando a demo menos previsivel.
- O projeto atual implementa mais conceitos, mas ainda nao garante o fluxo mais importante: documento oficial -> extracao com evidencia -> oferta canonica -> comparacao -> recomendacao explicavel.

## Matriz de requisitos versus projeto atual

| Requisito das referencias | Evidencia/necessidade | Implementacao atual | Status | Prioridade |
|---|---|---|---|---|
| Monitorar ofertas primarias | Objetivo central do PDF e transcricoes | Pipeline coleta CVM, ANBIMA, SRE, plataformas, Jina | Parcial | P1 |
| Foco inicial em FIIs/RV imobiliaria | Kickoff recomenda comecar por imobiliario | Sistema trata FII como produto, mas score/modelo ainda e mais renda fixa | Insuficiente | P0 |
| Prospecto/lamina como fonte oficial | Referencias dizem que documentos oficiais contem dados criticos | Baixa PDFs CVM-SRE e extrai alguns campos | Parcial | P1 |
| Extracao rastreavel | Produto financeiro precisa auditabilidade | Nao ha citacao por pagina/campo nem fila de revisao humana | Ausente | P1 |
| Normalizacao de taxas | Comparabilidade exige padronizacao metodologica | `normalizacao.py` cobre CDI/IPCA/PRE basico | Parcial | P1 |
| Benchmarks ANBIMA/B3/BCB | Referencias pedem balizar por mercado | BCB e ANBIMA existem, mas ANBIMA falha com 403 no teste e B3 FII nao aparece como fonte forte | Parcial | P1 |
| Indicadores de FII | DY, P/VP, preco de tela, patrimonio, IFIX, liquidez | Modelo nao possui campos dedicados para esses indicadores | Ausente | P0 |
| Comparacao com concorrentes | BTG quer saber XP/Itaú/Genial e gaps | Modulo competitivo existe, mas depende de dados frageis e dedupe simples | Parcial | P1 |
| Score explicavel | Analista precisa justificar prioridade | Score tem decomposicao por pesos, mas falta calibracao de negocio e evidencias | Parcial | P1 |
| Alertas | Necessario saber de ofertas grandes/relevantes | Telegram/Slack/WhatsApp existem | Parcial | P2 |
| GraphRAG/comparaveis historicos | Referencias e exemplo citam recuperacao semantica | Qdrant e grafo existem, mas sem evidencia documental e com custo runtime alto | Parcial | P2 |
| Relatorios analiticos | PDF pede relatorios quantitativos + interpretativos | `relatorio.py` existe e dashboard mostra visoes | Parcial | P2 |
| Validacao confiavel | Projeto academico/profissional precisa teste reprodutivel | Testes sem slow passam; suite completa falha em pipeline real | Insuficiente | P0 |

## Parte 2 - Revisao do projeto atual

### Pontos fortes

- Arquitetura modular: coletores, analytics, agentes, API, dashboard e persistencia estao separados.
- Uso de LangGraph para pipeline deterministico combina bem com coleta -> extracao -> analise -> alerta.
- Boa cobertura de testes unitarios para score, normalizacao, matching e partes de integracao.
- O projeto ja considera fontes relevantes: CVM, ANBIMA, BCB, plataformas, securitizadoras, RI e WhatsApp.
- O score ja tem decomposicao, confianca e penalizacao para dados incompletos.
- API e dashboard ja tornam a solucao demonstravel, ainda que com lacunas.

### Achados P0 - bloqueiam demonstracao de valor

#### P0.1 - A suite completa falha no pipeline real

Validacao executada:

```bash
pytest -q
```

Resultado: `108 passed, 1 skipped, 1 failed` em 279,52s.

A falha ocorre em `tests/test_gestor.py::TestRunPipeline::test_run_pipeline_real_retorna_dict`. O erro principal:

```text
TypeError: Type is not msgpack serializable: Series
```

O pipeline usa `MemorySaver` em `src/agents/gestor.py` e chama `gestor.ainvoke(...)`. Durante checkpoint, o estado contem objeto `pandas.Series` dentro de `macro/focus`, vindo da coleta macro, e o LangGraph nao consegue serializar. Isso significa que o pipeline real nao e confiavel para demo end-to-end.

Evidencias:

- `src/agents/gestor.py`: uso de `MemorySaver` e `gestor.ainvoke`.
- `src/agents/nodes/coletar.py`: grava `macro` diretamente no state.
- Falha de teste completa registrada em `pytest -q`.

Impacto: alto. A entrega final ao BTG precisa conseguir rodar de ponta a ponta.

#### P0.2 - O produto ainda nao esta otimizado para o foco recomendado: FIIs/ofertas imobiliarias

As referencias indicam que o caminho mais forte e comecar por FIIs/ofertas imobiliarias, porque sao mais publicas, listadas e comparaveis. O projeto atual aceita `fii`, mas nao modela os indicadores que realmente importam para esse tipo de oferta: dividend yield, P/VP, patrimonio, preco de tela, IFIX, liquidez diaria, segmento, estrategia, gestor, administrador e historico de proventos.

Evidencias:

- `src/db/models.py` modela `Oferta` com campos genericos de renda fixa, mas nao possui tabela/entidade de fundo ou indicadores de FII.
- `src/analytics/score.py` usa pesos genericos para premio de curva, rating, garantia, liquidez, volume, timing e origem.
- `streamlit_app.py` mostra score/spread/taxa, mas nao DY, P/VP, IFIX ou preco de tela.

Impacto: alto. O projeto pode parecer robusto tecnicamente, mas nao responder ao melhor recorte de negocio sugerido pelo parceiro.

#### P0.3 - Extracao de documentos nao alimenta a decisao principal

`node_extrair_documentos` extrai PDFs e salva `state["extracoes"]`, mas as informacoes extraidas nao sao reconciliadas automaticamente com `state["ofertas"]`, nao atualizam a oferta canonica antes do score e nao persistem uma trilha campo-a-campo com evidencia.

Evidencias:

- `src/agents/documentos.py` registra `state["extracoes"]`.
- `src/agents/nodes/analisar.py` calcula normalizacao e score sobre `state["ofertas"]`.
- `src/agents/nodes/persistir.py` persiste ofertas e documentos, mas nao ha entidade `ExtracaoCampo`/`Evidence`.

Impacto: alto. O projeto baixa e le documentos, mas a inteligencia final ainda depende muito dos campos que vieram do coletor.

### Achados P1 - risco alto de confiabilidade ou aderencia

#### P1.1 - Fontes externas estao frageis para uma demo reproduzivel

Durante a suite completa:

- ANBIMA retornou HTTP 403 para endpoints de precos/curvas.
- BTG e Genial via Playwright excederam timeout de 60s.
- Qdrant carregou modelo Hugging Face sem token, aumentando tempo e risco de rede.

Evidencias:

- Logs do `pytest -q`.
- `src/collectors/anbima.py` depende de credenciais/plano para endpoints de precos.
- `src/collectors/platforms.py` usa scraping generico de paginas publicas.
- `src/vectorstore/qdrant_store.py` carrega `neuralmind/bert-large-portuguese-cased` em runtime.

Impacto: alto. O projeto precisa separar modo demo deterministico de modo producao conectado.

#### P1.2 - O modelo canonico de dados e insuficiente para o dominio

O modelo atual tem `Oferta`, `Documento`, `MacroDiaria`, `ScoreLog` e `PipelineRun`. Ele nao representa bem:

- Serie/tranche de uma oferta.
- Fundo/ativo listado separado do evento de oferta.
- Coordenador, estruturador, distribuidor e fee de distribuicao como entidades.
- Benchmark snapshot por data.
- Evidencia documental por campo.
- Status de ciclo de vida: anunciado, reserva aberta, precificado, encerrado, cancelado.
- Revisao humana e qualidade por campo.

Impacto: alto. Sem isso, comparacao e auditoria ficam limitadas.

#### P1.3 - Score e explicavel por pesos, mas nao e explicavel por evidencia

O score atual devolve componentes e confianca, o que e bom. Mas ele nao mostra:

- Qual documento comprova cada campo.
- Qual benchmark foi usado e em qual data.
- Qual comparavel historico sustenta a conclusao.
- Quais premissas foram assumidas.
- Se houve revisao humana.

Evidencias:

- `src/analytics/score.py` possui decomposicao e confianca.
- `src/extractors/structured.py` extrai `confidence_score`, mas nao captura pagina, trecho, coordenada ou documento-fonte por campo.

Impacto: alto para um produto financeiro. O analista precisa confiar e auditar.

#### P1.4 - API de GraphRAG esta desalinhada com a documentacao

`docs/API.md` mostra chamada `POST /graphrag/query` com JSON `{"query": "..."}`. A implementacao em `src/api/app.py` declara `def graphrag_query(query: str, ...)`, o que em FastAPI tende a interpretar `query` como query parameter, nao body JSON.

Impacto: medio/alto. Quebra integracao e demo se o usuario seguir a documentacao.

#### P1.5 - Inteligencia competitiva ainda e contagem de fontes, nao inteligencia de distribuicao

`competitive_intel.py` calcula coverage, gaps, share e heatmap com base em `fonte` e `codigo`. Isso e um bom prototipo, mas ainda nao responde bem:

- Quais ofertas XP/Itaú/Genial tem que o BTG nao tem.
- Qual oferta e grande o suficiente para exigir acao comercial.
- Qual coordenador/gestor esta por tras.
- Qual fee de distribuicao existe.
- Qual janela de reserva esta fechando.

Impacto: medio/alto. A referencia do BTG e muito comercial; o modulo precisa amadurecer.

### Achados P2 - melhorias importantes

#### P2.1 - Os testes misturam unidade, integracao real e rede externa

`pytest -q -m "not slow"` passou com `98 passed, 12 deselected` em 40,04s. Isso e bom. A suite completa falhou por integracao real. O projeto deve separar claramente:

- Unitarios deterministas.
- Integracao com fixtures/mock.
- Smoke real com credenciais e rede.
- Testes manuais de demo.

#### P2.2 - O dashboard e util, mas ainda nao e a mesa operacional do analista

O dashboard tem ofertas, scoreboard, curva, comparacao e chat. Para o produto ideal, falta:

- Fila de novas ofertas e mudancas.
- Status de revisao de campos.
- Visualizacao de documento/evidencia.
- Ranking por urgencia comercial.
- Alertas por prazo de reserva.
- Comparacao FII: oferta vs preco de tela, P/VP, DY, IFIX, liquidez.

#### P2.3 - GraphRAG e busca semantica ainda nao usam documentos oficiais como fonte

O grafo atual e `emissor -> oferta <- coordenador`. Isso ajuda em perguntas simples, mas nao e um GraphRAG de documentos financeiros. O ideal e um grafo de fatos com fonte: emissor, fundo, serie, coordenador, documento, campo extraido, benchmark, evento e score.

#### P2.4 - ML pode estar aprendendo a heuristica, nao o mercado

Os modelos XGBoost/Ridge treinam em cima de ofertas e scores ja calculados. Isso pode ser util para aproximar o score heuristico, mas nao prova qualidade economica. Para virar produto, precisa de labels reais ou proxies melhores: adesao da oferta, demanda, spread final, performance secundaria, relevancia comercial, revisao do analista.

### Achados P3 - refinamentos

- A documentacao menciona tecnologias e numeros que precisam ser sincronizados com a implementacao real.
- Ha textos com encoding visualmente quebrado em alguns arquivos de codigo/documentacao quando vistos no terminal.
- Alguns `except Exception` silenciam contexto relevante.
- O repositorio esta com muitas mudancas e delecoes ja presentes; antes de uma entrega final, a arvore Git precisa ser limpa e organizada.

## Parte 3 - Pesquisa externa sintetizada

### O que produtos maduros fazem bem

1. Plataformas de primary market intelligence, como New Issue IQ, centralizam informacao fragmentada, capturam atualizacoes automaticamente, mantem feed de atividade e criam uma fonte unica de verdade para mesas envolvidas com novas emissoes.

2. Plataformas de emissao/capital markets, como Origin Markets e Covalent Capital, enfatizam fluxo de trabalho ponta a ponta: origem do dado, estruturacao, documentacao, colaboracao, historico, APIs e reducao de risco operacional.

3. Plataformas de fixed income analytics, como BondWave, ICE e Overbond, diferenciam-se por comparaveis, benchmarks, curvas, pricing, risco, analytics e capacidade de explicar spreads no contexto correto.

4. Fontes brasileiras oficiais precisam ser tratadas como infraestrutura de dados: CVM para registro/documentos, ANBIMA para precos/curvas/debentures/CRI/CRA, B3 para FIIs/listagem/preco/liquidez, BCB para macro.

5. Produtos de document intelligence auditavel, como Audentum, Structora e TextMine, apontam um padrao essencial: cada valor extraido precisa voltar para documento, pagina, trecho, timestamp, status de validacao e confianca.

### Implicacao para o BTG Intelligence

O projeto ideal deve combinar tres produtos em um:

- Um feed de mercado primario.
- Um motor de inteligencia documental auditavel.
- Um cockpit de decisao comercial para distribuicao.

Se qualquer uma dessas partes ficar fraca, o produto perde valor: sem feed, nao descobre; sem documento, nao confia; sem cockpit, nao vira acao.

## Parte 4 - Plano do melhor produto possivel

### Visao-alvo

Construir uma plataforma de inteligencia de ofertas primarias para o BTG que detecta novas ofertas, consolida documentos oficiais, extrai campos criticos com evidencias, compara com benchmarks e pares, prioriza oportunidades comerciais e explica cada recomendacao de forma auditavel.

O usuario principal e o analista/mesa de distribuicao. O produto nao deve parecer um dashboard generico de investimentos; deve parecer uma ferramenta de trabalho para decidir rapidamente:

- O que acabou de entrar no mercado?
- O que e grande/relevante?
- O que concorrentes estao distribuindo?
- Qual oferta compensa olhar agora?
- O que falta para eu confiar nesses dados?
- Qual argumento comercial e defensavel?

### Arquitetura-alvo

Fluxo recomendado:

```text
Fontes -> Raw Zone -> Document Library -> Extraction/Evidence -> Canonical Model
       -> Enrichment/Benchmarks -> Scoring/Comparables -> API -> Dashboard/Alerts
       -> Human Review -> Audit Trail -> Feedback/Model Improvement
```

Camadas:

1. Ingestao multi-fonte
   - Adaptadores separados por fonte.
   - Controle de freshness, status, erro, latencia e cobertura.
   - Modo demo com fixtures congeladas.
   - Modo conectado com credenciais e rede.

2. Biblioteca de documentos
   - Download, hash, deduplicacao, classificacao de tipo.
   - Prospecto, lamina, aviso ao mercado, anuncio de inicio, anuncio de encerramento, fato relevante, relatorio de rating.
   - Versionamento por oferta e por data.

3. Extracao auditavel
   - Schemas por tipo de ativo/documento.
   - Extracao campo-a-campo.
   - Evidencia por documento, pagina e trecho.
   - Confidence por campo, nao apenas por documento.
   - Validacoes deterministicas: formato de ISIN, datas, volume, taxa, CNPJ, soma de series.
   - Fila de revisao humana para campos de baixa confianca.

4. Modelo canonico
   - Oferta primaria como evento.
   - Ativo/fundo/emissor como entidades separadas.
   - Serie/tranche para renda fixa.
   - Benchmark snapshots por data.
   - Scores e alertas versionados.

5. Analytics
   - Comparaveis por produto, setor, emissor, rating, prazo, indexador, lastro e liquidez.
   - FII analytics: DY, P/VP, patrimonio, IFIX, preco de tela, desconto/premio da oferta, liquidez, segmento.
   - RF analytics: spread sobre curva, duration, rating, garantia, lastro, covenants, isencao fiscal.
   - Score explicavel com evidencias e premissas.

6. Experiencia operacional
   - Feed de novas ofertas.
   - Ranking de prioridade.
   - Tela 360 da oferta.
   - Comparacao com pares.
   - Gaps competitivos.
   - Alertas por tamanho, prazo, score, concorrente, cliente/segmento.
   - Exportacao de resumo executivo.

### Modelo de dados recomendado

Entidades principais:

- `OfertaPrimaria`: evento de oferta, status, datas, fonte principal, publico alvo, coordenadores, distribuidores, cronograma, links oficiais.
- `SerieOferta`: ISIN/codigo, produto, indexador, taxa, spread, vencimento, duration, volume, rating, garantia, lastro, covenants, regime fiduciario.
- `Emissor`: CNPJ, nome, setor, rating corporativo, historico de emissoes, relacionamento com coordenadores.
- `FundoImobiliario`: ticker, gestor, administrador, segmento, patrimonio, P/VP, DY, liquidez, IFIX, historico de proventos, preco de tela.
- `DocumentoOferta`: tipo, url, hash, versao, data, fonte, caminho local.
- `CampoExtraido`: campo, valor, normalizado, documento, pagina, trecho, confianca, validador, status de revisao.
- `BenchmarkSnapshot`: data, CDI, IPCA, Selic, curva DI, NTN-B, ANBIMA, IFIX, preco secundario.
- `Comparavel`: oferta base, oferta comparavel, criterio, distancia, justificativa.
- `ScoreOferta`: versao do modelo, dimensoes, score total, confianca, explicacao, evidencias.
- `Alerta`: regra, severidade, destinatario, status, timestamps e acao tomada.

### Score ideal

O score deve ser separado em tres notas:

1. Atratividade para o cliente
   - Rentabilidade/yield vs benchmark.
   - Risco, rating, garantia, lastro.
   - Liquidez e prazo.
   - Desconto/premio frente ao secundario, especialmente em FIIs.

2. Prioridade comercial para o BTG
   - Tamanho da oferta.
   - Prazo de reserva.
   - Relevancia do emissor/fundo.
   - Fee/remuneracao de distribuicao quando disponivel.
   - Gap competitivo: concorrente tem, BTG nao tem.

3. Confianca dos dados
   - Campos criticos preenchidos.
   - Evidencias oficiais.
   - Data freshness.
   - Validacao humana.
   - Divergencias entre fontes.

O dashboard pode mostrar uma nota consolidada, mas deve permitir abrir a decomposicao.

## Roadmap

### Fase 1 - MVP excelente: FII/ofertas imobiliarias

Objetivo: entregar uma demo forte, confiavel e alinhada ao recorte recomendado pelo BTG.

Implementar:

- Modelo canonico minimo para `OfertaPrimaria`, `FundoImobiliario`, `DocumentoOferta`, `CampoExtraido` e `ScoreOferta`.
- Fonte CVM/SRE/Fundos.NET para ofertas e documentos.
- Fonte B3/FII para ticker, preco de tela, liquidez e dados listados.
- Fonte complementar para DY, P/VP, patrimonio e historico.
- Extracao de prospecto/lamina com evidencias por pagina.
- Score FII com DY, P/VP, tamanho, liquidez, preco oferta vs preco tela, IFIX/CDI/IPCA, prazo de reserva e confianca.
- Dashboard com feed de ofertas, ranking, tela 360 e evidencias.
- Fixtures congeladas para demo offline.

Criterios de aceite:

- Rodar demo end-to-end sem credenciais pagas.
- Exibir pelo menos 5 ofertas reais/historicas de FII com documentos e campos criticos.
- Cada campo critico deve ter fonte e evidencia.
- `pytest -q -m "not slow"` deve passar.
- Um smoke test do pipeline demo deve passar em menos de 2 minutos.

### Fase 2 - Produto forte: benchmarks, alertas e competitividade

Objetivo: transformar o MVP em ferramenta de acompanhamento diario.

Implementar:

- ANBIMA/BCB como snapshots de benchmark versionados.
- Comparaveis historicos por fundo, segmento, gestor, indexador, prazo e rating.
- Alertas por score, prazo, tamanho e gap competitivo.
- API consistente com body schemas Pydantic.
- Dashboard de gaps por distribuidor/coordenador.
- Revisao humana para campos de baixa confianca.
- Separacao de testes: unit, integration-fixture, smoke-live.

Criterios de aceite:

- Mostrar por que uma oferta esta acima/abaixo de benchmark.
- Alertar oferta grande com prazo de reserva curto.
- Explicar score com dados, benchmark, comparaveis e evidencias.
- Nenhum endpoint documentado deve divergir da implementacao.

### Fase 3 - Produto completo: credito privado

Objetivo: expandir para CRI, CRA, debentures, notas comerciais e outros produtos com complexidade estrutural.

Implementar:

- Modelo de serie/tranche completo.
- Lastro, garantias, covenants, regime fiduciario e rating agency.
- Relatorios de rating como fonte documental.
- ANBIMA CRI/CRA/debentures como benchmark de mercado secundario.
- Comparacao por setor, rating, duration, indexador, estrutura e liquidez.
- Score especifico para credito privado.
- Inteligencia para emissores recorrentes e relacionamento com coordenadores.

Criterios de aceite:

- Suportar oferta com multiplas series.
- Extrair e evidenciar garantia, lastro, rating, taxa, vencimento, coordenador e cronograma.
- Comparar uma serie com pares equivalentes.
- Identificar divergencias entre CVM, ANBIMA e documento oficial.

### Fase 4 - Produto premium: inteligencia institucional

Objetivo: aproximar a experiencia de plataformas maduras de mercado primario.

Implementar:

- Feed quase em tempo real com deteccao de mudancas.
- Colaboracao: notas de analistas, responsaveis, status e historico.
- Trilha de auditoria completa.
- Integracao com CRM/listas de clientes/perfis.
- Relatorios executivos automaticos.
- Feedback loop: analista confirma relevancia, ajusta score e gera base de treino.
- Observabilidade: cobertura por fonte, latencia, taxa de erro, qualidade de extracao, freshness.

Criterios de aceite:

- Cada recomendacao deve ser auditavel.
- Cada alerta deve ter motivo, severidade, evidencia e acao sugerida.
- O sistema deve indicar claramente quando nao sabe ou quando falta documento.

## Plano tecnico de correcoes imediatas

1. Corrigir serializacao do state LangGraph.
   - Converter `pandas.Series`, `Timestamp`, `DataFrame` e numpy types para JSON-safe antes de gravar em `state`.
   - Adicionar teste para garantir que `PipelineState` e serializavel.

2. Criar modo demo deterministico.
   - Fixtures em `data/demo`.
   - Pipeline demo sem rede externa.
   - Dashboard com dados suficientes para apresentacao.

3. Integrar extracao ao modelo canonico.
   - Persistir campos extraidos.
   - Atualizar oferta antes de scoring.
   - Registrar evidencia por campo.

4. Focar FII no MVP.
   - Adicionar entidade/fields de FII.
   - Adicionar indicadores DY, P/VP, preco de tela, patrimonio e liquidez.
   - Criar score FII separado de score RF.

5. Ajustar API e documentacao.
   - Corrigir `/graphrag/query` para receber body JSON ou ajustar docs.
   - Garantir exemplos testados por `TestClient`.

6. Separar testes por perfil.
   - `pytest -q -m "not slow"` para CI padrao.
   - `pytest -q -m slow` apenas sob credenciais/rede.
   - Smoke demo obrigatorio.

## Validacao executada

```bash
pytest -q tests\test_score.py tests\test_normalizacao.py tests\test_matching.py tests\test_graphrag.py
```

Resultado: `37 passed in 26.27s`.

```bash
pytest -q -m "not slow"
```

Resultado: `98 passed, 12 deselected in 40.04s`.

```bash
pytest -q
```

Resultado original da revisao: `108 passed, 1 skipped, 1 failed in 279.52s`.

Falha principal original: `TypeError: Type is not msgpack serializable: Series`, no checkpoint do LangGraph durante `TestRunPipeline.test_run_pipeline_real_retorna_dict`.

Status apos primeira implementacao: corrigido. A suite completa passou com `112 passed, 1 skipped, 4 warnings in 246.69s`.

Status apos segunda implementacao: foi adicionado modo demo FII deterministico, acionado por `python main.py --demo --sem-pdfs` ou `POST /pipeline/run?demo=true`. O modo demo popula cinco ofertas FII, calcula score imobiliario, persiste evidencias demo e pula Qdrant, deteccao externa e alertas externos.

Tambem foram observados avisos/instabilidades:

- ANBIMA HTTP 403 para endpoints de precos/curvas.
- Timeout Playwright em BTG e Genial.
- Download/carregamento de modelo Hugging Face sem token.

## Proximos passos recomendados

1. Resolver o P0.1 primeiro: pipeline precisa rodar de ponta a ponta.
2. Reposicionar o MVP para FIIs/ofertas imobiliarias, com indicadores corretos.
3. Implementar extracao auditavel com evidencias antes de sofisticar ML.
4. Criar fixtures de demo e testes deterministas.
5. So depois expandir para credito privado completo.

## Conclusao

O projeto tem uma boa base tecnica, mas a melhor entrega possivel para o BTG nao e uma soma de features. E um produto de decisao. A prioridade deve ser reduzir incerteza operacional e aumentar confianca analitica: descobrir rapido, provar com documento, comparar corretamente e explicar a recomendacao.

Se o time alinhar o MVP em FIIs, corrigir o pipeline real, adicionar evidencia documental e transformar o score em uma explicacao auditavel, o projeto deixa de ser apenas um prototipo amplo e vira uma plataforma convincente de inteligencia competitiva para ofertas primarias.
