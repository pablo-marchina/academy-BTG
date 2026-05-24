from __future__ import annotations

import json
import logging
import re
from datetime import datetime
from typing import List, Optional

from langchain_core.messages import HumanMessage
from langchain_groq import ChatGroq

from ..config import settings
from ..models.raw import RawOffer

logger = logging.getLogger(__name__)

EXTRACT_PROMPT = """Extraia os campos da oferta primária abaixo.

A mensagem pode conter informações como: emissor, produto (CDB, LCI, LCA, CRI, CRA, debenture), 
taxa, indexador (CDI, IPCA, PRE), coordenador, rating, volume, vencimento.

Retorne APENAS um JSON válido com estes campos (deixe vazio se não encontrar):
{
  "emissor": "",
  "produto": "",
  "taxa_raw": "",
  "indexador": "",
  "coordenador": "",
  "rating": "",
  "vencimento": "",
  "volume_mm": null,
  "codigo": ""
}

Mensagem:
{texto}"""


def extrair_oferta_whatsapp(texto: str) -> Optional[RawOffer]:
    if not texto or not texto.strip():
        return None
    try:
        llm = ChatGroq(model="llama-3.3-70b-versatile", temperature=0)
        prompt = EXTRACT_PROMPT.format(texto=texto[:3000])
        resposta = llm.invoke([HumanMessage(content=prompt)])
        raw = resposta.content.strip()
        if raw.startswith("```"):
            raw = re.sub(r"^```(?:json)?\s*", "", raw)
            raw = re.sub(r"\s*```$", "", raw)
        dados = json.loads(raw)
        if not dados.get("emissor") and not dados.get("produto"):
            return None
        produto = (dados.get("produto") or "").lower()
        valido = produto in ("cdb", "lci", "lca", "cri", "cra", "debenture", "fii", "fip", "")
        if not valido:
            return None
        return RawOffer(
            codigo=dados.get("codigo", ""),
            emissor=dados.get("emissor", ""),
            produto=produto,
            indexador=dados.get("indexador", ""),
            taxa_raw=dados.get("taxa_raw", ""),
            vencimento=str(dados.get("vencimento", "")),
            rating=dados.get("rating"),
            coordenador=dados.get("coordenador"),
            volume_mm=dados.get("volume_mm"),
            data_coleta=datetime.now(),
            fonte="whatsapp",
        )
    except Exception as e:
        logger.warning(f"[WhatsApp] Erro extraindo oferta: {e}")
        return None


def processar_mensagem(texto: str) -> List[RawOffer]:
    ofertas = []
    blocos = re.split(r"\n\s*\n", texto.strip())
    for bloco in blocos:
        o = extrair_oferta_whatsapp(bloco)
        if o:
            ofertas.append(o)
    return ofertas


def whatsapp_webhook_handler(body: dict) -> List[RawOffer]:
    ofertas = []
    try:
        entries = body.get("entry", [])
        for entry in entries:
            changes = entry.get("changes", [])
            for change in changes:
                value = change.get("value", {})
                messages = value.get("messages", [])
                for msg in messages:
                    if msg.get("type") == "text":
                        texto = msg["text"]["body"]
                        logger.info(f"[WhatsApp] Mensagem recebida: {texto[:100]}...")
                        ofertas.extend(processar_mensagem(texto))
    except Exception as e:
        logger.warning(f"[WhatsApp] Erro no webhook: {e}")
    return ofertas
