from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Any

TIPOS_DOCUMENTO = {
    "lamina": ["lamina", "lamina da oferta", "material publicitario"],
    "prospecto": ["prospecto", "prospecto definitivo", "prospecto preliminar"],
    "anuncio_inicio": ["anuncio de inicio", "aviso ao mercado"],
    "anuncio_encerramento": ["anuncio de encerramento"],
    "comunicado": ["comunicado", "comunicacao"],
    "fato_relevante": ["fato relevante"],
    "regulamento": ["regulamento"],
    "suplemento": ["suplemento", "aditamento"],
}

CAMPOS_POR_TERMO = {
    "taxa_raw": ["remuneracao", "juros remuneratorios", "taxa di", "cdi", "ipca", "selic"],
    "cronograma": ["cronograma", "periodo de reserva", "liquidacao", "inicio da oferta"],
    "garantias": ["garantia", "alienacao fiduciaria", "cessao fiduciaria", "fidejussoria", "quirografaria"],
    "lastro": ["lastro", "creditos imobiliarios", "creditos do agronegocio", "recebiveis"],
    "rating": ["rating", "classificacao de risco", "agencia classificadora"],
    "coordenador": ["coordenador lider", "instituicao intermediaria lider", "coordenadores"],
    "ticker": ["codigo de negociacao", "ticker", "b3"],
    "preco_oferta": ["preco por cota", "preco de emissao", "valor unitario", "valor nominal unitario"],
    "volume_total": ["valor total", "montante total", "volume total"],
    "publico_alvo": ["publico alvo", "investidores qualificados", "investidores profissionais"],
    "participantes": ["administrador", "gestor", "custodiante", "escriturador"],
    "patrimonio_liquido": ["patrimonio liquido"],
    "numero_cotas": ["numero de cotas", "quantidade de cotas", "cotas emitidas"],
}


def classificar_documento(doc: dict[str, Any] | None) -> str:
    doc = doc or {}
    texto = _normalizar(" ".join(str(doc.get(k) or "") for k in ("nome_arquivo", "tipo", "url")))
    for tipo, termos in TIPOS_DOCUMENTO.items():
        if any(termo in texto for termo in termos):
            return tipo
    return "outro"


def score_documento(doc: dict[str, Any], lacunas: set[str] | None = None) -> tuple[int, str]:
    tipo = classificar_documento(doc)
    peso_tipo = {
        "lamina": 0,
        "prospecto": 1,
        "anuncio_inicio": 2,
        "suplemento": 3,
        "regulamento": 4,
        "comunicado": 5,
        "fato_relevante": 6,
        "anuncio_encerramento": 7,
        "outro": 9,
    }.get(tipo, 9)
    bonus = 0
    nome = _normalizar(f"{doc.get('nome_arquivo', '')} {doc.get('tipo', '')}")
    for campo in lacunas or set():
        if any(t in nome for t in CAMPOS_POR_TERMO.get(campo, [])):
            bonus -= 1
    return peso_tipo + bonus, nome


def paginas_relevantes(
    paginas: list[dict[str, Any]],
    tipo_documento: str = "outro",
    lacunas: set[str] | None = None,
    limite: int = 25,
) -> list[dict[str, Any]]:
    if not paginas:
        return []
    lacunas = lacunas or set(CAMPOS_POR_TERMO)
    termos = _termos_para_busca(tipo_documento, lacunas)
    ranqueadas = []
    for pagina in paginas:
        texto = _normalizar(pagina.get("texto"))
        score = sum(1 for termo in termos if termo in texto)
        if score:
            ranqueadas.append((score, int(pagina.get("pagina") or 0), pagina))

    essenciais = _paginas_essenciais(paginas, tipo_documento)
    selecionadas: dict[int, dict[str, Any]] = {
        int(p.get("pagina") or 0): p for p in essenciais if p.get("pagina")
    }
    for _score, _pagina_num, pagina in sorted(ranqueadas, key=lambda x: (-x[0], x[1])):
        if len(selecionadas) >= limite:
            break
        selecionadas[int(pagina.get("pagina") or 0)] = pagina
    return [selecionadas[k] for k in sorted(selecionadas)]


def texto_das_paginas(paginas: list[dict[str, Any]], max_chars: int = 45000) -> str:
    partes = []
    total = 0
    for pagina in paginas:
        bloco = f"\n\n--- PAGINA {pagina.get('pagina')} ---\n{pagina.get('texto', '')}"
        if total + len(bloco) > max_chars:
            break
        partes.append(bloco)
        total += len(bloco)
    return "".join(partes).strip()


def campos_faltantes_oferta(oferta: dict[str, Any] | None) -> set[str]:
    if not oferta:
        return set(CAMPOS_POR_TERMO)
    meta = oferta.get("metadata") or {}
    campos = {
        "taxa_raw",
        "cronograma",
        "garantias",
        "rating",
        "coordenador",
        "ticker",
        "preco_oferta",
        "volume_total",
        "publico_alvo",
        "participantes",
        "patrimonio_liquido",
        "numero_cotas",
    }
    faltantes = set()
    for campo in campos:
        if campo == "participantes":
            if not any(oferta.get(c) or meta.get(c) for c in ("administrador", "gestor", "custodiante", "escriturador")):
                faltantes.add(campo)
            continue
        if not (oferta.get(campo) or meta.get(campo)):
            faltantes.add(campo)
    return faltantes


def inventario_documento(
    doc: dict[str, Any],
    *,
    status: str,
    motivo: str = "",
    paginas_total: int | None = None,
    paginas_extraidas: int | None = None,
    campos_extraidos: list[str] | None = None,
) -> dict[str, Any]:
    caminho = doc.get("caminho_local")
    return {
        "documento_id": doc.get("id") or doc.get("codigo_oferta") or "",
        "codigo_oferta": doc.get("codigo_oferta") or doc.get("oferta_id") or "",
        "nome_arquivo": doc.get("nome_arquivo") or Path(str(caminho or "")).name,
        "tipo": classificar_documento(doc),
        "fonte": doc.get("fonte") or "",
        "url": doc.get("url") or "",
        "caminho_local": caminho or "",
        "status_download": "baixado" if caminho else "sem_pdf_local",
        "status_extracao": status,
        "motivo": motivo,
        "paginas_total": paginas_total,
        "paginas_extraidas": paginas_extraidas,
        "campos_extraidos": campos_extraidos or [],
    }


def _paginas_essenciais(paginas: list[dict[str, Any]], tipo_documento: str) -> list[dict[str, Any]]:
    if tipo_documento in {"lamina", "anuncio_inicio", "anuncio_encerramento"}:
        return paginas[: min(8, len(paginas))]
    if tipo_documento == "prospecto":
        return paginas[: min(5, len(paginas))] + paginas[-min(3, len(paginas)):]
    return paginas[: min(3, len(paginas))]


def _termos_para_busca(tipo_documento: str, lacunas: set[str]) -> set[str]:
    termos = set()
    for campo in lacunas:
        termos.update(CAMPOS_POR_TERMO.get(campo, []))
    if tipo_documento == "prospecto":
        termos.update(["principais caracteristicas", "fatores de risco", "destinacao dos recursos"])
    elif tipo_documento == "lamina":
        termos.update(["resumo da oferta", "cronograma", "dados da oferta"])
    elif tipo_documento.startswith("anuncio"):
        termos.update(["inicio da oferta", "encerramento", "liquidacao"])
    return termos


def _normalizar(valor: Any) -> str:
    texto = str(valor or "").lower()
    texto = unicodedata.normalize("NFKD", texto)
    texto = "".join(ch for ch in texto if not unicodedata.combining(ch))
    texto = re.sub(r"\s+", " ", texto)
    return texto.strip()


def extrair_texto_paginas(caminho: str, max_paginas: int = 50) -> list[dict]:
    from .prospecto import extrair_paginas_pdf
    paginas, total = extrair_paginas_pdf(caminho, max_paginas)
    return paginas
