from __future__ import annotations

import logging
from typing import Any, Dict, Optional

from ..config import settings

logger = logging.getLogger(__name__)


def enviar_whatsapp(mensagem: str, para: str = "") -> bool:
    if not settings.WHATSAPP_PHONE_NUMBER_ID or not settings.WHATSAPP_ACCESS_TOKEN:
        logger.warning("[WhatsApp] Credenciais nao configuradas")
        return False
    try:
        from pywa import WhatsApp
        wa = WhatsApp(
            phone_id=settings.WHATSAPP_PHONE_NUMBER_ID,
            token=settings.WHATSAPP_ACCESS_TOKEN,
        )
        wa.send_text(to=para or "default", body=mensagem[:4096])
        return True
    except Exception as e:
        logger.warning(f"[WhatsApp] Erro ao enviar: {e}")
        return False


def formatar_oferta(oferta: Dict[str, Any], score: Optional[float] = None) -> str:
    linhas = [
        f"*{oferta.get('emissor', '?')}* - {oferta.get('produto', '?').upper()}",
        f"  Taxa: {oferta.get('taxa_raw', '?')} | {oferta.get('indexador', '?')}",
    ]
    if oferta.get("rating"):
        linhas.append(f"  Rating: {oferta['rating']}")
    if oferta.get("coordenador"):
        linhas.append(f"  Coordenador: {oferta['coordenador']}")
    if score is not None:
        linhas.append(f"  Score: {score:.1f}")
    if oferta.get("vencimento"):
        linhas.append(f"  Vencimento: {oferta['vencimento']}")
    return "\n".join(linhas)


def alertar_via_whatsapp(ofertas: list, scores: Optional[list] = None, para: str = "") -> int:
    enviadas = 0
    for i, oferta in enumerate(ofertas[:5]):
        s = scores[i] if scores and i < len(scores) else None
        msg = formatar_oferta(oferta, s)
        if enviar_whatsapp(msg, para):
            enviadas += 1
    return enviadas
