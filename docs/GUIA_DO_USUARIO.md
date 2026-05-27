# Guia do Usuario - BTG Intelligence

## Visao geral

O BTG Intelligence acompanha, compara e analisa ofertas primarias do mercado brasileiro. A experiencia principal fica no frontend React, com telas para cockpit, screener de renda fixa, macro, comparacao, qualidade, operacoes e Raio-X 360.

## Como iniciar

### Backend

```powershell
.\venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
$env:API_AUTH_DISABLED='true'
.\venv\Scripts\uvicorn.exe src.api.app:app --host 127.0.0.1 --port 8000
```

Verifique a API em `http://127.0.0.1:8000/health`.

### Frontend

```powershell
cd frontend
npm ci
.\node_modules\.bin\vite.cmd --host 127.0.0.1 --port 5174
```

Acesse `http://127.0.0.1:5174`.

O frontend nao possui login e nao envia token. A variavel `VITE_API_KEY` nao e usada.

## Navegacao

- Dashboard/Cockpit: filtros, KPIs, tabela de ofertas e modal 360.
- Scoreboard: rankings e distribuicoes de score.
- Macro: indicadores, regime de mercado e curva DI.
- Comparar: ate 5 ofertas lado a lado.
- Qualidade: completude, evidencias, lacunas e fontes.
- Chat: perguntas ao GraphRAG.
- Operacoes: pipeline, complementos, historico, anomalias, drift e competitivo.

## Telas dedicadas

### Screener RF

Rota: `/screener-rf`

Triagem densa de renda fixa com filtros por indexador, rating minimo, prazo, coordenador, score minimo e quantidade de linhas. Tambem permite selecionar ofertas para comparacao.

### Dashboard Macro

Rota: `/dashboard-macro`

Consulta rapida de indicadores macroeconomicos, calendario e curva de juros.

### Raio-X 360

Rota: `/raio-x/:codigo`

Mostra identificacao, taxa, confianca, waterfall XAI, score por criterio, anomalias e acoes de comparacao/exportacao.

## Fluxos recomendados

1. Use o Cockpit para leitura ampla do mercado.
2. Abra ofertas promissoras no modal 360 ou no Raio-X.
3. Compare candidatas antes de priorizar.
4. Consulte Qualidade quando houver lacunas ou baixa confianca.
5. Use Operacoes para atualizar dados e gerar complementos.

## Solucao de problemas

### A tela mostra API offline

Confirme que o backend esta rodando em `http://127.0.0.1:8000` e reinicie o Vite se a tela estava aberta antes da mudanca.

### A API retorna 401

Para a entrega local, rode o backend com `API_AUTH_DISABLED=true`. O frontend nao envia credenciais.

### Rotas com codigos que possuem `/`

Abra pelos links internos do sistema ou use `encodeURIComponent` ao montar URLs manualmente.

## Validacoes antes da entrega

```powershell
cd frontend
.\node_modules\.bin\tsc.cmd -b
.\node_modules\.bin\vite.cmd build
```

```powershell
pytest -q
```
