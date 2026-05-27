# Guia de Entrega

Este guia descreve a entrega como repositorio limpo: codigo, testes, documentacao e configuracoes versionaveis. Bancos SQLite, PDFs baixados, indices Qdrant, logs, coverage, caches e builds locais sao artefatos gerados, ficam ignorados e nao precisam ser apagados para a entrega.

## Preparacao

```bash
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

Frontend:

```bash
cd frontend
npm ci
npm run build
```

Se o `npm` global estiver quebrado na maquina, rode os binarios locais depois do `npm ci`:

```bash
.\node_modules\.bin\tsc.cmd -b
.\node_modules\.bin\vite.cmd build
```

## Execucao Real

```bash
python main.py --dias 7 --sem-pdfs
streamlit run streamlit_app.py
uvicorn src.api.app:app --reload
```

## Testes

```bash
.\venv\Scripts\python.exe -m ruff check src tests --ignore=E501,F403,F401,E402,E701,F841,W291
.\venv\Scripts\python.exe -m pytest tests -q -m "not live" --tb=short
```

Para validar fontes externas reais:

```bash
$env:RUN_LIVE_TESTS="1"
pytest -q -m live
```

Os testes locais configuram `DATABASE_URL` para um SQLite temporario em `.pytest_tmp/`, evitando dependencia do banco local em `data/btg_intelligence.db`.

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

Para producao, preencha `FII_INDICADORES_PATH` com uma exportacao validada pelo time, preferencialmente de base contratada ou interna que consolide dados de B3/CVM e indicadores calculados.
