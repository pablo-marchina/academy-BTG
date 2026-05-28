# Coletores - BTG Intelligence

## Visao Geral

O sistema possui **29 coletores** que alimentam a base de ofertas primarias, dados macroeconomicos e indicadores de mercado.

**Status dos coletores:**

| Status | Significado |
|--------|-------------|
| Ativo | Registrado no pipeline e em producao |
| API | Consultavel via endpoint REST |
| Orfao | Codigo existe mas nao integrado |

---

## Coletores Ativos (no pipeline)

| Coletor | Fonte | O que coleta | Periodicidade | Classe/Funcao |
|---------|-------|-------------|---------------|----------------|
| `anbima.py` | API ANBIMA Data | Taxas de CRI, CRA, debentures primario | Diaria | `ANBIMACollector` |
| `bcb_collector.py` | API BCB SGS | SELIC, IPCA, IGPM, curva DI, Focus | Diaria | `BCBCollector` |
| `cvm.py` | CVM | Ofertas registradas, documentos, PDFs | Diaria | `CVMCollector` |
| `cvm_oferta.py` | CVM | Ofertas de valores mobiliarios | Diaria | `coletar_ofertas_cvm()` |
| `cvm_sre.py` | CVM SRE | Sistema de Registro de Emissores | Diaria | `CVMSRECollector` |
| `cvm_fii_cadastro.py` | CVM | Cadastro de FIIs (gestor, administrador) | Diaria | `coletar_cadastro_fii_por_nomes()` |
| `platforms.py` | BTG/XP/Genial | Ofertas de plataformas de investimento | Diaria | `PlatformCollector` |
| `jina_scraper.py` | Jina AI | Scraping de paginas de ofertas | Diaria | `JinaScraper` |
| `securitizadoras.py` | Securitizadoras | Ofertas de CRI/CRA de securitizadoras | Diaria | `SecuritizadoraCollector` |
| `ri_empresas.py` | RI das empresas | Dados de Relacao com Investidores | Diaria | `RICollector` |
| `rating_agencies.py` | Ag. de rating | Classificacoes de risco | Diaria | `RatingAgencyCollector` |
| `fii_indicadores.py` | Multiplas fontes | Indicadores de FIIs (DY, P/VP, vacancia) | Diaria | `coletar_indicadores_fii_fontes_oficiais()` |
| `cnpj_publico.py` | BrasilAPI | Dados cadastrais de CNPJs | Diaria | `coletar_cnpjs_publicos()` |
| `calendar_br.py` | Calculo interno | Dias uteis B3, feriados | N/A | `eh_dia_util()`, `obter_feriados_b3()` |
| `calendar_macro.py` | BCB/ANBIMA | Calendario de eventos macroeconomicos | N/A | `obter_calendario_macro()` |
| `source_catalog.py` | Catalogo interno | Ranking e categoria de fontes | N/A | `source_rank()`, `source_category()` |

---

## Coletores via API (consultaveis por endpoint)

| Coletor | Endpoint | O que expoe |
|---------|----------|-------------|
| `anbima_secundario.py` | `GET /competitive/secundario/{tipo}` | Taxas de mercado secundario CRI/CRA/debenture |
| `tesouro.py` | `GET /macro/tesouro` | Curva do Tesouro Direto (precos e taxas) |
| `brapi.py` | `GET /market/brapi/{ticker}` | Cotacoes e indicadores de acoes |
| `calendar_macro.py` | `GET /macro/calendar` | Eventos macroeconomicos e feriados B3 |
| `whatsapp_collector.py` | `POST /webhook/whatsapp` | Recebimento de mensagens WhatsApp |

---

## Coletores Orfaos (codigo presente, nao integrado ao pipeline)

| Coletor | O que faz | Status |
|---------|-----------|--------|
| `cvm_dfp.py` | Demonstracoes Financeiras CVM (DFP) | Disponivel como `coletar_dfp_emissores()` |
| `cvm_ipe.py` | Informacoes Periodicas CVM (IPE) | Usado por `sentiment.py` |
| `fundamentus.py` | Dados fundamentalistas de FIIs | Funcao `coletar_fii()` disponivel |
| `yahoo_finance.py` | Cotacoes FII via Yahoo Finance | Funcao `coletar_yahoo_fii()` disponivel |
| `base.py` | Classe base para coletores | Utilizado por `anbima.py` |

---

## Utilitarios

| Modulo | Funcao | Descricao |
|--------|--------|-----------|
| `pipeline.py` | `CollectionPipeline` | Orquestrador principal de coleta |
| `scheduler.py` | `iniciar_scheduler()` | Agendador automatico via APScheduler |
| `rss_news.py` | `buscar_noticias_emissor()` | Busca de noticias RSS para analise de sentimento |

---

## Pipeline de Coleta

Fluxo executado por `CollectionPipeline.run()`:

```
anbima ──┐
cvm ─────┤
cvm_oferta ─┤
cvm_sre ────┤
platforms ──┤─── asyncio.gather() ───→ consolidar() ───→ dedup() ───→ enriquecer()
jina ───────┤
complementares ─┘
macro ──────────┘
```

Ver `PIPELINE.md` para detalhes do pipeline completo com analise e persistencia.
