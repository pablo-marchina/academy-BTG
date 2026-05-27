from __future__ import annotations

import json
import logging
import re
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

from ..config import settings

logger = logging.getLogger(__name__)


class TermosOfertaRF(BaseModel):
    taxa: Optional[float] = Field(None, description="Taxa da oferta em percentual anual")
    indexador: Optional[str] = Field(None, description="Indexador: CDI, IPCA+, Prefixado, DI, %CDI")
    prazo_meses: Optional[int] = Field(None, description="Prazo da oferta em meses")
    ticket_minimo: Optional[float] = Field(None, description="Valor mínimo para investimento")
    pagina_dos_termos: Optional[int] = Field(None, description="Número da página onde os termos foram encontrados")
    trecho_dos_termos: Optional[str] = Field(None, max_length=500, description="Trecho do texto onde os termos aparecem")


class TermosEmissaoFII(BaseModel):
    volume: Optional[float] = Field(None, description="Volume da emissão em reais")
    qtde_cotas: Optional[int] = Field(None, description="Quantidade de cotas ofertadas")
    preco_emissao: Optional[float] = Field(None, description="Preço de emissão por cota")
    taxa_adm_contratual: Optional[float] = Field(None, description="Taxa de administração contratual em % a.a.")
    pagina: Optional[int] = Field(None, description="Número da página")
    trecho: Optional[str] = Field(None, max_length=500, description="Trecho do texto")


PAGINAS_CHAVE_REGEX = [
    r"taxa\s*de\s*juros",
    r"remuneração",
    r"indexador",
    r"spread",
    r"cupom",
    r"lock.up",
    r"faixa\s*indicativa",
    r"destinação\s*dos\s*recursos",
    r"principais\s*características",
    r"prazo\s*de\s*vigência",
    r"valor\s*nominal",
    r"quantidade\s*de\scotas",
    r"preço\s*de\s*emissão",
    r"taxa\s*de\s*administração",
]


def _selecionar_paginas_chave(paginas_texto: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    paginas_chave = []
    for pagina in paginas_texto:
        texto = pagina.get("texto", "")
        if any(re.search(pattern, texto, re.IGNORECASE) for pattern in PAGINAS_CHAVE_REGEX):
            paginas_chave.append(pagina)
    if not paginas_chave and paginas_texto:
        paginas_chave = paginas_texto[:15]
    return paginas_chave


def _extrair_via_llm(texto: str, schema: dict) -> Optional[dict]:
    try:
        from groq import Groq
        client = Groq(api_key=settings.GROQ_API_KEY)
        resp = client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[
                {
                    "role": "system",
                    "content": (
                        "Você é um extrator de termos econômicos de prospectos de ofertas públicas. "
                        "Extraia APENAS os campos que aparecem literalmente no texto fornecido. "
                        "Se um campo não for encontrado, retorne null. "
                        "Responda APENAS com JSON válido, sem explicações."
                    ),
                },
                {"role": "user", "content": f"Texto do prospecto:\n\n{texto[:15000]}\n\nExtraia os campos: {json.dumps(schema)}"},
            ],
            temperature=0.0,
            response_format={"type": "json_object"},
        )
        return json.loads(resp.choices[0].message.content)
    except Exception as e:
        logger.error(f"Erro na extração via LLM: {e}")
        return None


def extrair_termos_prospecto(
    texto_por_pagina: List[Dict[str, Any]],
    tipo_oferta: str = "rf",
) -> Optional[Dict[str, Any]]:
    paginas_chave = _selecionar_paginas_chave(texto_por_pagina)

    texto_concatenado = "\n".join(p["texto"] for p in paginas_chave)

    if tipo_oferta.lower() in ("fii", "fiagro"):
        schema = TermosEmissaoFII.model_json_schema()
    else:
        schema = TermosOfertaRF.model_json_schema()

    resultado = _extrair_via_llm(texto_concatenado, schema)
    if resultado is None:
        return None

    resultado["paginas_analisadas"] = len(paginas_chave)
    resultado["total_paginas"] = len(texto_por_pagina)
    resultado["tipo_oferta"] = tipo_oferta

    return resultado
