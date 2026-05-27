import io
import logging
import zipfile
from datetime import datetime
from typing import List, Optional, Tuple

import httpx
import pandas as pd

from src.config import settings

from ..models.raw import RawDocument, RawOffer

logger = logging.getLogger(__name__)

URL_ZIP = settings.cvm_oferta_distrib_url
PRODUTOS_RF = {
    "debênture", "debentures", "debêntures",
    "cri", "cra", "cdb", "lci", "lca",
    "nota promissória", "nota promissoria",
    "letra financeira",
    "cotas de fii", "cotas de fip", "cotas de fiagro - fii",
    "cotas de fiagro", "cotas de fundo",
    "fii", "fip",
}


async def coletar_ofertas_cvm(data_inicio) -> Tuple[List[RawOffer], List[RawDocument]]:
    async with httpx.AsyncClient(timeout=settings.CVM_TIMEOUT, follow_redirects=True) as client:
        resp = await client.get(URL_ZIP)
        if resp.status_code != 200:
            logger.warning(f"[CVM-Oferta] ZIP retornou {resp.status_code}")
            return [], []

        ofertas = []
        with zipfile.ZipFile(io.BytesIO(resp.content)) as z:
            if "oferta_distribuicao.csv" in z.namelist():
                with z.open("oferta_distribuicao.csv") as f:
                    df = pd.read_csv(f, sep=";", encoding="latin-1", dtype=str, on_bad_lines="skip")
                    logger.info(f"[CVM-Oferta] oferta_distribuicao.csv: {len(df)} registros")
                    ofertas.extend(_parse_ofertas(df, data_inicio))

            if "oferta_resolucao_160.csv" in z.namelist():
                with z.open("oferta_resolucao_160.csv") as f:
                    df160 = pd.read_csv(f, sep=";", encoding="latin-1", dtype=str, on_bad_lines="skip")
                    logger.info(f"[CVM-Oferta] oferta_resolucao_160.csv: {len(df160)} registros")
                    ofertas.extend(_parse_resolucao160(df160, data_inicio))

        logger.info(f"[CVM-Oferta] Total: {len(ofertas)} ofertas RF encontradas")
        return ofertas, []


def _parse_ofertas(df: pd.DataFrame, data_inicio) -> List[RawOffer]:
    ofertas = []
    if "Data_Emissao" in df.columns:
        df["Data_Emissao"] = pd.to_datetime(df["Data_Emissao"], errors="coerce", dayfirst=True)
        df = df[df["Data_Emissao"] >= pd.Timestamp(data_inicio)]

    for _, row in df.iterrows():
        produto = str(row.get("Tipo_Ativo", "") or "").strip().lower()
        if produto not in PRODUTOS_RF:
            continue
        emissor = str(row.get("Nome_Emissor", "") or "").strip()
        if not emissor:
            continue
        cnpj_emissor = str(row.get("CNPJ_Emissor", "") or "").strip()
        data_emissao = str(row.get("Data_Emissao", "") or "")
        data_reg_csv = str(row.get("Data_Registro", "") or "")
        especie = str(row.get("Especie", "") or "").strip()
        forma = str(row.get("Forma", "") or "").strip()
        prazo_dias = str(row.get("Prazo_Dias", "") or "").strip()
        quantidade = str(row.get("Quantidade", "") or "").strip()
        metadata = {}
        if cnpj_emissor:
            metadata["cnpj_emissor"] = cnpj_emissor
        if data_emissao and data_emissao != "NaT":
            metadata["data_emissao"] = data_emissao
        if data_reg_csv and data_reg_csv != "NaT":
            metadata["data_registro"] = data_reg_csv
        if especie:
            metadata["especie"] = especie
        if forma:
            metadata["forma"] = forma
        if prazo_dias:
            metadata["prazo_dias"] = prazo_dias
        if quantidade:
            metadata["quantidade"] = quantidade
        ofertas.append(RawOffer(
            codigo=str(row.get("Numero_Registro_Oferta", "") or ""),
            emissor=emissor,
            produto=produto.replace(" ", "_"),
            indexador="",
            taxa_raw=str(row.get("Juros", "") or ""),
            vencimento=str(row.get("Data_Vencimento", "") or ""),
            coordenador=str(row.get("Nome_Lider", "") or ""),
            volume_mm=_parse_valor(row.get("Valor_Total")),
            data_coleta=datetime.now(),
            fonte="cvm_oferta",
            metadata=metadata,
        ))
    return ofertas


def _parse_resolucao160(df: pd.DataFrame, data_inicio) -> List[RawOffer]:
    ofertas = []
    if "Data_Registro" in df.columns:
        df["Data_Registro"] = pd.to_datetime(df["Data_Registro"], errors="coerce", dayfirst=True)
        df = df[df["Data_Registro"] >= pd.Timestamp(data_inicio)]

    for _, row in df.iterrows():
        produto = str(row.get("Valor_Mobiliario", "") or "").strip().lower()
        if produto not in PRODUTOS_RF:
            continue
        emissor = str(row.get("Nome_Emissor", "") or "").strip()
        if not emissor:
            continue
        cnpj_emissor = str(row.get("CNPJ_Emissor", "") or "").strip()
        data_emissao = str(row.get("Data_Emissao", "") or "")
        data_registro = str(row.get("Data_Registro", "") or "")
        especie = str(row.get("Especie", "") or "").strip()
        forma = str(row.get("Forma", "") or "").strip()
        metadata = {}
        if cnpj_emissor:
            metadata["cnpj_emissor"] = cnpj_emissor
        if data_emissao and data_emissao != "NaT":
            metadata["data_emissao"] = data_emissao
        if data_registro and data_registro != "NaT":
            metadata["data_registro_resolucao"] = data_registro
        if especie:
            metadata["especie"] = especie
        if forma:
            metadata["forma"] = forma
        ofertas.append(RawOffer(
            codigo=str(row.get("Numero_Requerimento", "") or ""),
            emissor=emissor,
            produto=produto.replace(" ", "_"),
            indexador="",
            taxa_raw="",
            vencimento="",
            rating=None,
            coordenador=str(row.get("Nome_Lider", "") or ""),
            volume_mm=_parse_valor(row.get("Valor_Total_Registrado")),
            data_coleta=datetime.now(),
            fonte="cvm_resolucao160",
            metadata=metadata,
        ))
    return ofertas


def _parse_valor(valor) -> Optional[float]:
    if not valor:
        return None
    try:
        v = float(valor.replace(",", ".").strip())
        return round(v / 1_000_000, 2)
    except (ValueError, AttributeError):
        return None
