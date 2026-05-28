# Frontend - BTG Intelligence

SPA React 19 + TypeScript + Vite + Recharts.

## Estrutura

```
src/
├── api.ts              — Cliente centralizado da API (request, tipos, funcoes)
├── App.tsx             — Roteamento principal (React Router)
├── App.css / index.css — Estilos globais
├── main.tsx            — Entry point
├── components/         — Componentes reutilizaveis
│   ├── SeloConfianca.tsx   — Indicador de confianca (alta/media/baixa)
│   ├── SeloTaxaEstimada.tsx— Badge de taxa observada vs. estimada
│   ├── VerFonte.tsx        — Tag de fonte de dados com link
│   └── XAIWaterfall.tsx    — Grafico waterfall de decomposicao XAI
└── pages/              — Paginas (cada uma e uma rota)
    ├── ScreenerRF.tsx       — /screener-rf  — Tabela de ofertas RF com filtros
    ├── RaioX.tsx            — /raio-x/:codigo — Visao 360 de uma oferta
    └── DashboardMacro.tsx   — /dashboard-macro — Indicadores macroeconomicos
```

## Paginas

| Rota | Componente | Descricao |
|------|-----------|-----------|
| `/` | App.tsx (Dashboard) | Cockpit com scoreboard, macro, comparar, qualidade, chat |
| `/screener-rf` | ScreenerRF | Tabela de ofertas de renda fixa com filtros, ordenacao e export CSV |
| `/raio-x/:codigo` | RaioX | Visao 360 completa: header, waterfall, score, docs, evidencias, FII, anomalias, conflitos |
| `/dashboard-macro` | DashboardMacro | KPI cards, curva DI, calendario economico, feriados B3 |
| `/comparar` | App.tsx (ComparePanel) | Comparacao lado a lado de ofertas |

## Fluxo de Dados

1. Cada pagina importa funcoes de `api.ts` (ex.: `fetchOffer360`, `fetchOffers`, `fetchMacro`)
2. `api.ts` usa `request()` que adiciona `Authorization` header (se `VITE_API_KEY` configurada) e trata erros com `ApiError`
3. Paginas consomem os tipos exportados (`Offer`, `MacroData`, etc.) — sem duplicacao de interfaces

## Como Adicionar Nova Pagina

1. Criar arquivo em `src/pages/NovaPagina.tsx`
2. Importar funcoes de `../api`
3. Adicionar rota em `App.tsx`: `<Route path="/nova-rota" element={<NovaPagina />} />`
4. Usar tipos de `api.ts` (`Offer`, etc.) — nao redeclarar interfaces locais

## Build

```bash
cd frontend
npm ci
npm run build     # saída em dist/
npm run dev       # dev server com HMR
```
