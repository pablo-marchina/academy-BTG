from __future__ import annotations

import logging
import zipfile
from datetime import datetime
from io import BytesIO, StringIO
from typing import Any, Dict, List, Optional

import pandas as pd
import requests

logger = logging.getLogger(__name__)

CVM_IPE_BASE = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS"


def _baixar_ipe(ano: int = 2026) -> Optional[pd.DataFrame]:
    url = f"{CVM_IPE_BASE}/ipe_cia_aberta_{ano}.zip"
    try:
        resp = requests.get(url, timeout=30)
        resp.raise_for_status()

        with zipfile.ZipFile(BytesIO(resp.content)) as z:
            csv_files = [f for f in z.namelist() if f.endswith(".csv")]
            if not csv_files:
                logger.warning(f"Nenhum CSV encontrado no ZIP IPE {ano}")
                return None
            with z.open(csv_files[0]) as f:
                content = f.read().decode("latin1")
                df = pd.read_csv(StringIO(content), sep=";", encoding="latin1", low_memory=False)
                return df
    except Exception as e:
        logger.error(f"Erro ao baixar IPE {ano}: {e}")
        return None


def buscar_fatos_relevantes(
    emissor: Optional[str] = None,
    dias: int = 30,
    limite: int = 50,
) -> List[Dict[str, Any]]:
    ano = datetime.now().year
    df = _baixar_ipe(ano)
    if df is None:
        return []

    try:
        if "DT_REFER" in df.columns:
            df["DT_REFER"] = pd.to_datetime(df["DT_REFER"], dayfirst=True, errors="coerce")
            data_corte = datetime.now() - pd.Timedelta(days=dias)
            df = df[df["DT_REFER"] >= data_corte]
    except Exception:
        pass

    if emissor and "DENOM_SOCIAL" in df.columns:
        df = df[df["DENOM_SOCIAL"].str.contains(emissor, case=False, na=False)]

    TYPE_COL = "TIPO" if "TIPO" in df.columns else "ESPECIE"
    if TYPE_COL in df.columns:
        df = df[df[TYPE_COL].str.contains("FATO RELEVANTE|COMUNICADO|AVISO", case=False, na=False)]

    resultados = []
    for _, row in df.head(limite).iterrows():
        resultados.append({
            "data": str(row.get("DT_REFER", "")),
            "emissor": str(row.get("DENOM_SOCIAL", "")),
            "tipo": str(row.get(TYPE_COL, "")),
            "assunto": str(row.get("ASSUNTO", row.get("DESCRICAO", ""))),
            "categoria": str(row.get("CATEGORIA", "")),
            "data_coleta": datetime.now().isoformat(),
        })

    return resultados
