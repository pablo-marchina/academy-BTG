from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, Dict, Optional

from ..extractors.schema import CAMPOS_EXATOS, CAMPOS_NUMERICOS, CAMPOS_SEMANTICOS, avaliar_completeza
from ..extractors.structured import extrair_prospecto

logger = logging.getLogger(__name__)


def avaliar_extracao(extraido: Dict[str, Any]) -> Dict[str, Any]:
    erros = extraido.get("erros", [])
    confidence = extraido.get("confidence_score", 0)
    completeza = avaliar_completeza(extraido)
    campos_ok = sum(
        1 for c in ["emissor", "produto", "indexador", "taxa_raw"]
        if extraido.get(c)
    )

    return {
        "confidence": confidence,
        "completeza": round(completeza, 2),
        "n_erros": len(erros),
        "erros": erros,
        "precisa_re_extracao": completeza < 0.4 or campos_ok < 2,
        "n_campos_preenchidos": campos_ok,
    }


def re_extrair(
    caminho_pdf: str,
    tentativa: int = 1,
    max_tentativas: int = 2,
) -> Optional[Dict[str, Any]]:
    if tentativa > max_tentativas:
        logger.warning(f"[Reflexivo] Max tentativas atingido para {caminho_pdf}")
        return None

    logger.info(f"[Reflexivo] Re-extraindo {Path(caminho_pdf).name} (tentativa {tentativa}/{max_tentativas})")

    try:
        resultado = extrair_prospecto(caminho_pdf, max_paginas=30, modo_detalhado=(tentativa > 1))
        extraido_dict = resultado.model_dump()

        if resultado.sucesso and resultado.extraido.confidence_score >= 0.5:
            return extraido_dict

        if tentativa < max_tentativas:
            return re_extrair(caminho_pdf, tentativa + 1)

        return extraido_dict

    except Exception as e:
        logger.error(f"[Reflexivo] Erro na re-extracao: {e}")
        return None
