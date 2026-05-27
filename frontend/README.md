# BTG Intelligence Frontend

Dashboard React + TypeScript + Vite para visualizar ofertas, indicadores macro, detalhes 360 e consultas ao agente GraphRAG exposto pela API do projeto.

## Requisitos

- Node.js compativel com o lockfile do projeto.
- Backend/API rodando em paralelo quando for usar dados reais do dashboard.

## Comandos

```bash
npm ci
npm run dev
npm run build
npm run lint
```

Quando o `npm` global da maquina estiver indisponivel, os checks principais podem ser executados pelos binarios locais:

```bash
.\node_modules\.bin\tsc.cmd -b
.\node_modules\.bin\vite.cmd build
```

## Entrega

`node_modules`, `dist`, caches e logs sao artefatos locais ignorados. A entrega versionavel deste frontend e composta por `src/`, `public/`, configs TypeScript/Vite/ESLint e `package-lock.json`.
