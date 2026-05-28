# Banco de Dados - BTG Intelligence

## Tecnologia
SQLite local (arquivo: `data/btg_intelligence.db`). ORM: SQLAlchemy 2.0.

## Schema (11 tabelas)

### `ofertas` - Tabela principal (~79 colunas)
| Grupo | Campos | Descricao |
|-------|--------|-----------|
| Identificacao | codigo, emissor, produto, indexador, isin, ticker | Dados basicos da oferta |
| Taxas | taxa_raw, taxa_cdi, taxa_ipca, taxa_pre, taxa_liquida, spread_curva_bps | Valores financeiros |
| Score | score_atratividade, score_confianca, cluster_peers, qualidade_dados | Metricas de qualidade |
| Rating | rating, is_rating_estimado | Nota de credito |
| Volume | volume_mm, volume_pts, lastro_pts | Tamanho da emissao |
| Prazo | vencimento, prazo_dias, prazo_reserva_dias, duration_pts | Prazos |
| FII | segmento_fii, gestor, administrador, patrimonio_mm, dividend_yield, p_vp, preco_oferta, preco_tela, liquidez_diaria_mm | Dados de fundos |
| CNPJ | cnpj, cnpj_emissor, cnpj_fundo, razao_social_cnpj, nome_fantasia, municipio, uf, cnae_fiscal_descricao | Dados cadastrais |
| Metadados | metadata_json (JSON), data_coleta, criado_em, atualizado_em | Dados flexiveis |

### `documentos` - Documentos associados as ofertas
id, oferta_id, nome_arquivo, url, caminho_local, tipo, emissor, codigo_oferta, data_documento, fonte, metadata_json

### `extracoes_campos` - Evidencias extraidas de documentos
id, documento_id, oferta_id, campo, valor, valor_normalizado, confianca, pagina, evidencia, status_revisao, metadata_json

### `macro_diaria` - Indicadores macroeconomicos diarios
id, data, selic_atual, selic_proxima, ipca_12m, ipca_proximo_12m, igpm_12m, ptax_dolar, regime_mercado, curva_di, +15 indicadores

### `score_logs` - Logs de score
id, oferta_id, score_total, score_confianca, decomposicao (JSON), +12 campos de componentes de score

### `pipeline_runs` - Historico de execucoes do pipeline
id, data_inicio, data_fim, duracao_segundos, n_ofertas, n_documentos, n_erros, erros, baixou_pdfs, status

### `prospecto_pdf` - PDFs de prospectos baixados
id, numero_requerimento, url_origem, sha256, path_local, tamanho_bytes, codigo_oferta

### `prospecto_extracao` - Extracoes LLM de prospectos
id, pdf_id, llm_model, status, termos_json, validacao_falhas_json

### `fundamentus_fii` - Indicadores persistidos de FIIs
ticker, segmento, cotacao, dividend_yield, p_vp, vacancia_fisica, vacancia_financeira, liquidez_diaria, patrimonio_liq_mm, numero_cotistas

Apesar do nome historico da tabela, ela guarda indicadores FII vindos de Fundamentus, CVM/B3 e Yahoo Finance quando esses dados enriquecem uma oferta.

### `alertas_competitivos` - Alertas de mercado
id, tipo, criticidade, mensagem, oferta_id, oferta_codigo, oferta_emissor, valor, threshold, detalhes (JSON), lido, descartado

### `controle_alertas` - Controle de deduplicacao de alertas
chave (PK), ultimo_alerta

## Metadados de Enriquecimento

Dados que nao justificam uma tabela propria ficam em `ofertas.metadata_json`. Exemplos:

- `dados_extras.cvm_dfp`: demonstracoes financeiras CVM DFP por CNPJ do emissor.
- `fontes_indicadores_fii`: origem por campo de indicadores FII.
- `campo_fontes`: fonte, ranking e rastreabilidade de campos preenchidos.
- `lacuna_motivos`: motivo de campos ausentes ou nao observados.

## Migracoes
Gerenciadas pelo `src/db/engine.py`, que cria tabelas e adiciona colunas incrementais em SQLite. Migracoes Alembic estao em `src/db/alembic/versions/`.
