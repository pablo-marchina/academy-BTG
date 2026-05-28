# Extratores - BTG Intelligence

## Visao Geral

Responsaveis por extrair dados estruturados de documentos de ofertas primarias (prospectos, escrituras, editais).

---

## Modulos

### `documentos_pdf.py`
Extracao de dados de documentos PDF utilizando Groq LLM.

**Funcao principal:** `extrair_documento()`  
**Retorna:** dict com campos extraidos, confidence_score, erros  
**Input:** Caminho do PDF, tipo de documento, schema de extracao

### `ocr.py`
OCR para documentos escaneados ou imagens.

**Funcao principal:** `ocr_imagem()`  
**Dependencia:** Tesseract OCR  
**Uso:** Pre-processamento antes da extracao LLM

### `pdf_downloader.py`
Download de PDFs de URLs.

**Funcao principal:** `baixar_pdf()`  
**Retorna:** Caminho local do arquivo baixado  
**Tratamento:** Timeout, retry, validacao de integridade

### `prospecto.py`
Processamento generico de prospectos.

**Funcoes:**
- `extrair_campos_prospecto()` - Extrai campos conhecidos
- `validar_prospecto()` - Valida estrutura minima

### `prospecto_discovery.py`
Descoberta automatica de prospectos em fontes publicas.

**Funcao principal:** `descobrir_prospectos()`  
**Endpoint:** `POST /prospecto/discovery/{codigo}`

### `prospecto_extractor.py`
Extracao de dados de prospectos com schema definido.

**Funcao principal:** `extrair_prospecto()`  
**Endpoint:** `POST /prospecto/extrair/{codigo}`

### `prospecto_validador.py`
Validacao de dados extraidos contra fontes oficiais.

**Funcao principal:** `validar_extracao()`  
**Endpoint:** `POST /prospecto/baixar/{codigo}`

### `schema.py`
Schema de campos extraiveis de documentos.

**Constantes:**
- `CAMPOS_EXATOS` - Campos literais (emissor, produto, ISIN)
- `CAMPOS_NUMERICOS` - Campos numericos (taxa, volume)
- `CAMPOS_SEMANTICOS` - Campos interpretados (tipo de garantia)

**Funcao:** `avaliar_completeza()` - Mede completude da extracao

### `structured.py`
Extracao estruturada com pipeline de validacao.

**Funcao principal:** `extrair_prospecto()`  
**Retorna:** dict com campos validados e metadados de confianca  
**Uso:** Fluxo principal de extracao no pipeline LangGraph

---

## Fluxo de Extracao

```
PDF baixado
    → OCR (se necessario)
        → Extracao LLM via Groq
            → Validacao contra schema
                → Armazenamento no banco (ExtracaoCampo)
                    → Reconciliacao entre fontes
```

## Endpoints Relacionados

| Metodo | Rota | Descricao |
|--------|------|-----------|
| POST | `/prospecto/discovery/{codigo}` | Descobrir prospectos |
| POST | `/prospecto/baixar/{codigo}` | Baixar prospecto |
| POST | `/prospecto/extrair/{codigo}` | Extrair dados do prospecto |
| GET | `/ofertas/{codigo}/evidencias` | Evidencias extraidas |
