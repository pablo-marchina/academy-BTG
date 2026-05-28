# Guia do Usuario - BTG Intelligence

## Visao geral

O BTG Intelligence acompanha, compara e analisa ofertas primarias do mercado brasileiro. A experiencia principal fica no frontend React, com telas para cockpit, screener de renda fixa, macro, comparacao, qualidade, operacoes e Raio-X 360.

## Como iniciar

### Backend

```powershell
.\venv\Scripts\activate
pip install -r requirements.txt
Copy-Item .env.example .env
.\venv\Scripts\uvicorn.exe src.api.app:app --host 127.0.0.1 --port 8000
```

Para uso local, confirme no `.env`: `ENV=development` e `API_AUTH_DISABLED=true`.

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

## Frescor dos dados

O aviso "Dados antigos. Ultima coleta ha X dia(s)" usa a ultima execucao registrada da pipeline em `pipeline_runs.criado_em`, exposta por `/health` e `/stats` como `ultima_coleta`.

Isso significa:

- A tela pode estar exibindo todas as ofertas salvas no banco e ainda assim mostrar "dados antigos" se a pipeline nao roda ha mais de 6 horas.
- O Cockpit busca `/ofertas?limite=1000`; se o banco tem menos de 1000 ofertas, ele carrega todo o universo persistido.
- A tabela principal prioriza score e filtros de decisao, nao necessariamente recencia de coleta.
- A aba Operacoes mostra o historico da pipeline, status do scheduler e a proxima execucao agendada.

Como verificar se a base esta fresca:

```powershell
Invoke-RestMethod "http://127.0.0.1:8000/health"
Invoke-RestMethod "http://127.0.0.1:8000/stats"
Invoke-RestMethod "http://127.0.0.1:8000/pipeline/historico?limite=5"
Invoke-RestMethod "http://127.0.0.1:8000/pipeline/scheduler/status"
```

Como atualizar manualmente:

```powershell
Invoke-RestMethod -Method Post "http://127.0.0.1:8000/pipeline/run?force=true"
```

Se a ultima coleta continuar antiga, verifique se o backend foi iniciado com o scheduler ativo e se `COLETA_STARTUP_CATCHUP=true` no `.env`.

## Solucao de problemas

### A tela mostra API offline

Confirme que o backend esta rodando em `http://127.0.0.1:8000` e reinicie o Vite se a tela estava aberta antes da mudanca.

### A API retorna 401

Para a entrega local, rode o backend com `API_AUTH_DISABLED=true`. O frontend nao envia credenciais.

### A tela mostra dados antigos

Abra a aba Operacoes e confira "Scheduler e frescor". Se o scheduler estiver offline, reinicie o backend. Se estiver ativo mas a ultima coleta passar de 6 horas, execute a coleta manual ou aguarde a proxima execucao periodica configurada em `COLETA_INTERVALO_MINUTOS`.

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
