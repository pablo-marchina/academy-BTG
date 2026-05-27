from __future__ import annotations

import hashlib
import logging
import shutil
import tempfile
from pathlib import Path
from typing import Optional

import requests
from tenacity import retry, stop_after_attempt, wait_exponential

from ..db.engine import SessionLocal
from ..db.models import Documento

logger = logging.getLogger(__name__)

PDF_STORAGE = Path("data/pdfs")
PDF_STORAGE.mkdir(parents=True, exist_ok=True)
MIN_PDF_SIZE = 50 * 1024


@retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
def _baixar_pdf(url: str) -> Optional[bytes]:
    try:
        resp = requests.get(url, timeout=30, stream=True)
        resp.raise_for_status()
        content = resp.content
        if len(content) < MIN_PDF_SIZE:
            logger.warning(f"PDF muito pequeno ({len(content)} bytes): {url}")
            return None
        if not content[:4] == b"%PDF":
            logger.warning(f"Arquivo não parece ser PDF: {url}")
            return None
        return content
    except Exception as e:
        logger.error(f"Erro ao baixar PDF {url}: {e}")
        raise


def _calcular_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def _salvar_pdf(content: bytes, sha: str) -> Path:
    path = PDF_STORAGE / f"{sha}.pdf"
    if not path.exists():
        with tempfile.NamedTemporaryFile(delete=False, suffix=".pdf") as tmp:
            tmp.write(content)
            tmp_path = Path(tmp.name)
        shutil.move(str(tmp_path), str(path))
        logger.debug(f"PDF salvo: {path}")
    return path


def baixar_prospecto(
    url: str,
    oferta_id: str,
    id_requerimento: Optional[str] = None,
) -> Optional[dict]:
    session = SessionLocal()
    try:
        content = _baixar_pdf(url)
        if content is None:
            return None

        sha = _calcular_sha256(content)

        existing = session.query(Documento).filter(
            Documento.oferta_id == oferta_id,
            Documento.url == url,
        ).first()
        if existing:
            logger.info(f"Documento já existe para {oferta_id}: {url}")
            return {"id": existing.id, "sha256": sha, "path": existing.nome_arquivo}

        path = _salvar_pdf(content, sha)

        doc = Documento(
            oferta_id=oferta_id,
            nome_arquivo=f"{sha}.pdf",
            url=url,
            tipo="prospecto",
            fonte="cvm_sre",
        )
        session.add(doc)
        session.commit()

        return {
            "id": doc.id,
            "sha256": sha,
            "path": str(path),
            "tamanho_bytes": len(content),
        }
    except Exception as e:
        session.rollback()
        logger.error(f"Falha ao baixar prospecto {url}: {e}")
        return None
    finally:
        session.close()
