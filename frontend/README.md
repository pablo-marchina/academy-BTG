# BTG Intelligence Frontend

Aplicacao React + TypeScript + Vite para visualizar ofertas, indicadores macro, detalhes 360, qualidade de dados, comparacoes, operacoes de pipeline e consultas ao GraphRAG.

## Requisitos

- Node.js compativel com o `package-lock.json`.
- API FastAPI rodando em `http://127.0.0.1:8000`.

## Comandos

```powershell
npm ci
npm run dev
npm run build
npm run lint
```

Em maquinas sem `npm` global disponivel depois da instalacao:

```powershell
.\node_modules\.bin\tsc.cmd -b
.\node_modules\.bin\vite.cmd build
```

## API local

O Vite encaminha `/api/*` para `http://127.0.0.1:8000`.

O frontend nao usa login, token Bearer ou `VITE_API_KEY`. Tambem nao precisa de `VITE_API_BASE_URL` no desenvolvimento local. Para a entrega local, suba o backend com:

```powershell
$env:API_AUTH_DISABLED='true'
.\venv\Scripts\uvicorn.exe src.api.app:app --host 127.0.0.1 --port 8000
```

## Entrega

Devem ser versionados `src/`, `public/`, configs TypeScript/Vite/ESLint, `package.json` e `package-lock.json`. `node_modules`, `dist`, caches e logs sao artefatos locais ignorados.
