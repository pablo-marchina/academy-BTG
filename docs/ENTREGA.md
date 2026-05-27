# Checklist de Entrega

## Antes de apresentar

```powershell
.\venv\Scripts\activate
$env:API_AUTH_DISABLED='true'
.\venv\Scripts\uvicorn.exe src.api.app:app --host 127.0.0.1 --port 8000
```

```powershell
cd frontend
.\node_modules\.bin\vite.cmd --host 127.0.0.1 --port 5174
```

## Validacoes recomendadas

```powershell
pytest -q
```

```powershell
cd frontend
.\node_modules\.bin\tsc.cmd -b
.\node_modules\.bin\vite.cmd build
```

## Fora da entrega versionavel

- `venv/`
- `node_modules/`
- caches `.pytest_cache/`, `.mypy_cache/`, `.ruff_cache/`
- `logs/`
- bancos SQLite locais, WAL/SHM e arquivos temporarios
- projetos completos usados apenas como referencia externa
