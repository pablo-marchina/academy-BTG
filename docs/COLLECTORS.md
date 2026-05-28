# Coletores - BTG Intelligence

## Visao Geral

O sistema combina coletores de ofertas, documentos, macroeconomia, cadastro, indicadores de mercado e fontes complementares. A regra operacional e simples: coletores de oferta materializam `RawOffer`; coletores complementares enriquecem ofertas ja identificadas.

## Status

| Status | Significado |
|---|---|
| Ativo | Registrado no pipeline principal |
| Enriquecimento | Complementa ofertas existentes, sem criar oferta nova |
| API | Consultavel por endpoint REST |
| Utilitario | Apoio interno, base ou catalogo |

## Coletores Ativos no Pipeline

| Coletor | Fonte | O que coleta | Papel |
|---|---|---|---|
| `anbima.py` | API ANBIMA | Titulos privados, CRI, CRA, debentures, FII, FIP | Oferta |
| `cvm.py` | CVM IPE | Documentos e PDFs de emissoes | Documento |
| `cvm_oferta.py` | CVM | Ofertas de valores mobiliarios | Oferta |
| `cvm_sre.py` | CVM SRE | Registros e ofertas | Oferta |
| `platforms.py` | BTG, XP, Genial | Ofertas publicas em plataformas | Oferta |
| `jina_scraper.py` | Jina | Fallback/scraping de paginas publicas | Oferta |
| `securitizadoras.py` | Securitizadoras | Evidencias publicas de CRI/CRA/debentures | Oferta candidata |
| `ri_empresas.py` | Relacoes com investidores | Comunicados e evidencias | Complementar |
| `rating_agencies.py` | Agencias de rating | Ratings publicos | Complementar |
| `bcb_collector.py` | BCB SGS/Focus | SELIC, IPCA, IGP-M, Focus, curva DI sintetica | Macro |
| `tesouro.py` | Tesouro Transparente | Curva/precos do Tesouro | Macro/API |
| `anbima_secundario.py` | ANBIMA Data | Taxas secundarias CRI/debenture | Macro/API |

## Enriquecimentos Oficiais

| Modulo | Fonte | Como entra |
|---|---|---|
| `cnpj_publico.py` | BrasilAPI | Enriquece ofertas com dados cadastrais por CNPJ |
| `cvm_fii_cadastro.py` | CVM | Enriquece FIIs com gestor, administrador e cadastro |
| `cvm_dfp.py` | CVM DFP | Anexa demonstracoes financeiras em `metadata.dados_extras.cvm_dfp` por CNPJ do emissor |
| `fii_indicadores.py` | B3/CVM/Fundamentus | Enriquece FIIs com ticker, DY, P/VP, patrimonio, liquidez e preco |
| `fundamentus.py` | Fundamentus | Fonte complementar de indicadores de FIIs |
| `yahoo_finance.py` | Yahoo Finance | Cotacoes e indicadores por ticker real observado na oferta |

DFP, Fundamentus e Yahoo Finance nao sao mais tratados como coletores orfaos. Eles entram como enriquecimentos da `CollectionPipeline` e aparecem no `relatorio_expansao.enriquecimentos` ou nas fontes de campos FII.

## Coletores via API

| Coletor | Endpoint | Observacao |
|---|---|---|
| `anbima_secundario.py` | `GET /competitive/secundario/{tipo}` | Retorna lista vazia quando endpoint esta indisponivel ou sem permissao |
| `tesouro.py` | `GET /macro/tesouro` | Descobre recurso via CKAN e retorna lista vazia em 404 |
| `brapi.py` | `GET /market/brapi/{ticker}` | Indicadores e cotacoes |
| `yahoo_finance.py` | `GET /market/fii/{ticker}` | Cotacao e indicadores de FII |
| `calendar_macro.py` | `GET /macro/calendar` | Eventos macro e feriados B3 |
| `whatsapp_collector.py` | `POST /webhook/whatsapp` | Entrada de mensagens WhatsApp |

## Fluxo de Coleta

```text
anbima
cvm / cvm_oferta / cvm_sre
platforms / jina
securitizadoras / ri_empresas / rating_agencies
macro BCB / Tesouro / ANBIMA secundario
        -> consolidar
        -> deduplicar
        -> normalizar produtos
        -> enriquecer: cadastro FII, CNPJ publico, CVM DFP, indicadores FII, Yahoo Finance
```

## Resiliencia

- ANBIMA 403 indica credencial sem permissao para o recurso. O coletor retorna vazio e a pipeline segue.
- BCB SGS pode falhar em bloco quando uma serie nao existe. O coletor tenta series individualmente.
- Tesouro e ANBIMA secundario podem retornar 404 por mudanca de recurso. Os coletores retornam lista vazia.
- BTG/Genial podem dar timeout em Playwright. Jina roda como fallback paralelo e a fonte de plataforma fica vazia.
- Austin Rating/DNS e outras fontes complementares degradam para indisponivel sem abortar a execucao.

Ver [PIPELINE.md](PIPELINE.md) para o fluxo completo LangGraph e [CONFIG.md](CONFIG.md) para variaveis de ambiente.
