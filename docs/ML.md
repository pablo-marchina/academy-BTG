# Machine Learning - BTG Intelligence

## Visao Geral

Tres modelos ML complementam o score deterministico para previsao e deteccao de anomalias.

## XGBoost (`score_xgb.py`)

**Funcao**: Prever score de atratividade

**Features**:
- Premio sobre curva (bps)
- Rating numerico
- Prazo em meses
- Volume da emissao
- Tipo de garantia (encoding)
- Presenca do emissor
- Indexador (CDI, IPCA, PRE)

**Treinamento**:
```bash
python main.py --treinar-ml
# ou via API:
curl -X POST http://127.0.0.1:8000/ml/treinar
```

**Predicao**:
```bash
curl -X POST http://127.0.0.1:8000/ml/prever/BRENEVDBSOR8
```

**Explicabilidade (SHAP)**:
```bash
curl http://127.0.0.1:8000/ml/explicar/BRENEVDBSOR8
```
Retorna SHAP values para cada feature, permitindo entender o porque da predicao.

## ML Scoring (`score_ml.py`)

**Funcao**: Modelo alternativo de scoring usando scikit-learn (Random Forest ou Gradient Boosting)

**Diferencas do XGBoost**:
- Usa scikit-learn nativo
- Menos parametros para tuning
- Ideal para benchmarks

## Deteccao de Anomalias (`anomalies.py`)

**Metodo**: Isolation Forest + Z-score

**Detecta**:
- Ofertas com spread muito acima/abaixo do esperado
- Scores inconsistentes com o peer group
- Taxas fora da curva para o produto/indexador

**Endpoint**:
```bash
curl http://127.0.0.1:8000/ml/anomalias
```

## Drift Monitoring (`drift_monitor.py`)

**Metodo**: Population Stability Index (PSI)

**Monitora**:
- Distribuicao de scores ao longo do tempo
- Distribuicao de spreads
- Mudancas no perfil das ofertas

**Interpretacao**:
- PSI < 0.10: sem mudanca significativa
- PSI 0.10-0.25: mudanca moderada
- PSI > 0.25: mudanca significativa (requer investigacao)

**Refrescamento**:
```bash
curl -X POST http://127.0.0.1:8000/ml/drift/refresh
```
