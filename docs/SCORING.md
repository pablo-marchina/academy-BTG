# Scoring - BTG Intelligence

## Visao Geral

O sistema de scoring avalia a atratividade de ofertas primarias usando 12 criterios ponderados. O score final varia de 0 a 100, onde:
- **70+**: Alta atratividade
- **50-69**: Media atratividade  
- **0-49**: Baixa atratividade

## Criterios e Pesos

| # | Criterio | Peso | Descricao |
|---|----------|------|-----------|
| 1 | Premio sobre curva | 20% | Spread da oferta vs curva DI ANBIMA para o mesmo prazo |
| 2 | Rating | 15% | Nota de credito (AAA=10, AA+=9, ..., CCC=1) |
| 3 | Garantia | 12% | Tipo de garantia (real=10, fidejussoria=5, sem=0) |
| 4 | Liquidez | 10% | Volume da emissao vs peer group |
| 5 | Lastro | 10% | Qualidade do lastro (credito, imovel, direito creditorio) |
| 6 | Presenca do emissor | 8% | Frequencia do emissor no mercado |
| 7 | Timing | 8% | Janela de mercado (proximidade de feriados, copom) |
| 8 | Origem da informacao | 6% | Confianca da fonte (CVM=10, ANBIMA=8, Plataforma=6, RSS=3) |
| 9 | Complexidade | 5% | Estrutura simples vs complexa (CRI/CRA com subordinacao) |
| 10 | Prazo de reserva | 3% | Dias para reserva (quanto menor, melhor) |
| 11 | Duration | 2% | Prazo em meses (curto=melhor para conservador, longo=melhor para agressivo) |
| 12 | Confianca dos dados | 1% | Qualidade e completude dos dados coletados |

## Scores Especializados

### Renda Fixa (`score_rf.py`)
Foca em spread, rating, garantia e prazo. Usa curva DI para calculo de premio.

### Renda Variavel (`score_rv.py`)
Foca em liquidez, volatilidade, governança e perspectivas setoriais.

### Fundos Imobiliarios (`score_fii.py`)
Foca em dividend yield, P/VP, vacancia, liquidez diaria e qualidade do gestor.

### Machine Learning (`score_ml.py`, `score_xgb.py`)
Modelo XGBoost treinado com dados historicos para prever score de atratividade. Inclui SHAP values para explicabilidade.

## Componentes do Score

O score e decomposto em componentes individuais armazenados na tabela `score_logs`:
- `premio_curva`, `rating_pts`, `garantia_pts`, `liquidez_pts`
- `volume_pts`, `lastro_pts`, `issuer_presenca_pts`, `timing_pts`
- `origem_pts`, `complexidade_pts`, `prazo_reserva_pts`, `duration_pts`

## Clusterizacao

Ofertas sao agrupadas por similaridade (K-means) para comparacao entre pares. Clusters sao atualizados a cada execucao do pipeline.
