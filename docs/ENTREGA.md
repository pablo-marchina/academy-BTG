# Guia de Entrega

## Demo

```bash
python main.py --demo --sem-pdfs
streamlit run streamlit_app.py
```

## Testes

```bash
pytest -q
```

Para validar fontes externas reais:

```bash
$env:RUN_LIVE_TESTS="1"
pytest -q -m live
```

## Fontes de Indicadores FII

O projeto consulta fontes reais no pipeline:

- B3: `https://sistemaswebb3-listados.b3.com.br/fundsListedPage/FII`
- CVM Dados Abertos: `https://dados.cvm.gov.br/dataset/fie-medidas`
- CVM Dados Abertos: `https://dados.cvm.gov.br/dataset/fii-doc-inf_mensal`
- CVM Dados Abertos: `https://dados.cvm.gov.br/dataset/adm_fii-cad`
- Fundamentus gratuito: `https://www.fundamentus.com.br/detalhes.php?interface=mobile&papel=TICKER`

Essas fontes cobrem universo listado, informes, medidas, cadastro regulatorio e indicadores calculados gratuitos via Fundamentus. O projeto grava `fonte_indicadores_fii` e `fontes_indicadores_fii` em cada oferta enriquecida para deixar a origem auditavel. O sistema nao estima nem aproxima dados financeiros: campos entram quando sao observados em fonte identificada ou em arquivo local explicitamente validado pelo time. Quando uma fonte gratuita nao fornece um campo, o sistema deixa a lacuna em aberto em vez de inventar valor. Como DY/PVP/liquidez podem depender de calculo ou fornecedor de mercado, o projeto tambem aceita `FII_INDICADORES_PATH` somente quando o time informar explicitamente um arquivo local validado:

```env
FII_INDICADORES_PATH=
```

`data/indicadores_fii.example.csv` e apenas um exemplo/demo de formato:

```csv
ticker,segmento,dividend_yield,p_vp,patrimonio,liquidez_diaria,cotacao,fonte
BTLG11,Logistica,9.84%,0.94,R$ 4.20 bi,R$ 8.50 mi,R$ 101.20,demo_formato
```

Para producao, preencha `FII_INDICADORES_PATH` com uma exportacao validada pelo time, preferencialmente de base contratada ou interna que consolide dados de B3/CVM e indicadores calculados.
