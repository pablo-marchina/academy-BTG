from __future__ import annotations

import io
import logging
import re
import zipfile
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

import httpx
import pandas as pd

from src.config import settings

logger = logging.getLogger(__name__)

# Known CVM DFP account codes for key financial indicators
CD_CONTA = {
    "ativo_total": r"^1\b",
    "passivo_total": r"^2\b",
    "patrimonio_liquido": r"^2\.03\b",
    "caixa_equivalentes": r"^1\.01\.01\b",
    "aplicacoes_financeiras_curto": r"^1\.01\.02\b",
    "disponivel": r"^(1\.01\.01|1\.01\.02)\b",
    "divida_curto_prazo": r"^2\.01\b",
    "divida_longo_prazo": r"^2\.02\b",
    "passivo_circulante": r"^2\.01\b",
    "receita_liquida": r"^3\.0[34]\b",
    "lucro_bruto": r"^3\.02\b",
    "lucro_liquido": r"^3\.11\b",
    "ebit": r"^3\.0[56]\b",
    "depreciacao_amortizacao": r"^(3\.05\.0[12]|6\.01\.01\.0[12])\b",
    "resultado_financeiro": r"^3\.0[67]\b",
    "ativo_circulante": r"^1\.01\b",
    "ativo_nao_circulante": r"^1\.02\b",
}

GRUPO_BPA = "DF Consolidado - Balan"
GRUPO_DRE = "DF Consolidado - Demonstra"


@dataclass
class IndicadorEmissor:
    cnpj: str
    razao_social: str
    ano: int
    ativo_total: float | None = None
    passivo_total: float | None = None
    patrimonio_liquido: float | None = None
    disponivel: float | None = None
    divida_curto_prazo: float | None = None
    divida_longo_prazo: float | None = None
    receita_liquida: float | None = None
    lucro_liquido: float | None = None
    ebit: float | None = None
    resultado_financeiro: float | None = None
    ativo_circulante: float | None = None
    fonte: str = "cvm_dfp"
    data_extracao: str = field(default_factory=lambda: datetime.now().isoformat())

    @property
    def divida_total(self) -> float | None:
        if self.divida_curto_prazo is not None and self.divida_longo_prazo is not None:
            return self.divida_curto_prazo + self.divida_longo_prazo
        return None

    @property
    def divida_liquida(self) -> float | None:
        d = self.divida_total
        disp = self.disponivel
        if d is not None and disp is not None:
            return d - disp
        return None

    @property
    def roe(self) -> float | None:
        if self.lucro_liquido is not None and self.patrimonio_liquido and self.patrimonio_liquido > 0:
            return self.lucro_liquido / self.patrimonio_liquido
        return None

    @property
    def roa(self) -> float | None:
        if self.lucro_liquido is not None and self.ativo_total and self.ativo_total > 0:
            return self.lucro_liquido / self.ativo_total
        return None

    @property
    def margem_liquida(self) -> float | None:
        if self.lucro_liquido is not None and self.receita_liquida and self.receita_liquida > 0:
            return self.lucro_liquido / self.receita_liquida
        return None

    @property
    def divida_ebitda(self) -> float | None:
        if self.divida_liquida is not None and self.ebit is not None and self.ebit > 0:
            return self.divida_liquida / self.ebit
        return None

    @property
    def cobertura_juros(self) -> float | None:
        if self.ebit is not None and self.resultado_financeiro is not None and self.resultado_financeiro < 0:
            return self.ebit / abs(self.resultado_financeiro)
        return None

    @property
    def liquidez_corrente(self) -> float | None:
        if self.ativo_circulante is not None and self.passivo_circulante and self.passivo_circulante > 0:
            return self.ativo_circulante / self.passivo_circulante
        return None


def _dfp_zip_url(ano: int) -> str:
    return f"{settings.cvm_dfp_base_url}/dfp_cia_aberta_{ano}.zip"


async def coletar_dfp_emissores(
    cnpjs: list[str] | None = None,
    anos: list[int] | None = None,
) -> dict[str, IndicadorEmissor]:
    anos = anos or [datetime.now().year - i for i in range(settings.CVM_DFP_YEARS_BACK)]
    resultado: dict[str, IndicadorEmissor] = {}

    async with httpx.AsyncClient(timeout=settings.CVM_TIMEOUT, follow_redirects=True) as client:
        for ano in sorted(anos, reverse=True):
            try:
                url = _dfp_zip_url(ano)
                resp = await client.get(url)
                if resp.status_code != 200:
                    logger.debug(f"[DFP] ZIP {ano} retornou HTTP {resp.status_code}")
                    continue

                indicadores = _parse_dfp_zip(resp.content, ano, cnpjs)
                for cnpj, ind in indicadores.items():
                    if cnpj not in resultado:
                        resultado[cnpj] = ind

                logger.info(f"[DFP] {ano}: {len(indicadores)} emissores extraidos")
            except Exception as e:
                logger.warning(f"[DFP] Falha ao processar {ano}: {e}")

    logger.info(f"[DFP] Total: {len(resultado)} emissores com indicadores")
    return resultado


def _parse_dfp_zip(
    content: bytes, ano: int, cnpjs_filtro: list[str] | None = None
) -> dict[str, IndicadorEmissor]:
    indicadores: dict[str, IndicadorEmissor] = {}

    try:
        z = zipfile.ZipFile(io.BytesIO(content))
    except zipfile.BadZipFile:
        return indicadores

    bpa = _ler_csv_dfp(z, "BPA_con", ano)
    bpp = _ler_csv_dfp(z, "BPP_con", ano)
    dre = _ler_csv_dfp(z, "DRE_con", ano)

    if bpa is None and bpp is None and dre is None:
        return indicadores

    cnpjs = set()
    for df in [bpa, bpp, dre]:
        if df is not None and "CNPJ_CIA" in df.columns:
            cnpjs.update(df["CNPJ_CIA"].dropna().unique())

    for cnpj in sorted(cnpjs):
        cnpj_clean = re.sub(r"\D+", "", str(cnpj))
        if cnpjs_filtro and cnpj_clean not in cnpjs_filtro:
            continue

        razao = ""
        for df in [bpa, bpp, dre]:
            if df is not None:
                rows = df[df["CNPJ_CIA"] == cnpj]
                if not rows.empty:
                    razao = str(rows.iloc[0].get("DENOM_CIA", ""))
                    break

        ind = IndicadorEmissor(cnpj=cnpj_clean, razao_social=razao, ano=ano)

        if bpa is not None:
            bpa_cnpj = bpa[bpa["CNPJ_CIA"] == cnpj]
            ultimo = bpa_cnpj[bpa_cnpj["ORDEM_EXERC"] == "ÚLTIMO"]
            if ultimo.empty:
                ultimo = bpa_cnpj
            ind.ativo_total = _buscar_conta(ultimo, CD_CONTA["ativo_total"])
            ind.ativo_circulante = _buscar_conta(ultimo, CD_CONTA["ativo_circulante"])
            caixa = _buscar_conta(ultimo, CD_CONTA["caixa_equivalentes"])
            apl_curto = _buscar_conta(ultimo, CD_CONTA["aplicacoes_financeiras_curto"])
            if caixa is not None or apl_curto is not None:
                ind.disponivel = (caixa or 0) + (apl_curto or 0)

        if bpp is not None:
            bpp_cnpj = bpp[bpp["CNPJ_CIA"] == cnpj]
            ultimo = bpp_cnpj[bpp_cnpj["ORDEM_EXERC"] == "ÚLTIMO"]
            if ultimo.empty:
                ultimo = bpp_cnpj
            ind.passivo_total = _buscar_conta(ultimo, CD_CONTA["passivo_total"])
            ind.patrimonio_liquido = _buscar_conta(ultimo, CD_CONTA["patrimonio_liquido"])
            ind.divida_curto_prazo = _buscar_conta(ultimo, CD_CONTA["divida_curto_prazo"])
            ind.divida_longo_prazo = _buscar_conta(ultimo, CD_CONTA["divida_longo_prazo"])

        if dre is not None:
            dre_cnpj = dre[dre["CNPJ_CIA"] == cnpj]
            ultimo = dre_cnpj[dre_cnpj["ORDEM_EXERC"] == "ÚLTIMO"]
            if ultimo.empty:
                ultimo = dre_cnpj
            ind.receita_liquida = _buscar_conta(ultimo, CD_CONTA["receita_liquida"])
            ind.lucro_liquido = _buscar_conta(ultimo, CD_CONTA["lucro_liquido"])
            ind.ebit = _buscar_conta(ultimo, CD_CONTA["ebit"])
            ind.resultado_financeiro = _buscar_conta(ultimo, CD_CONTA["resultado_financeiro"])

        indicadores[cnpj_clean] = ind

    return indicadores


def _ler_csv_dfp(z: zipfile.ZipFile, prefixo: str, ano: int) -> pd.DataFrame | None:
    for nome in z.namelist():
        if nome.startswith(f"dfp_cia_aberta_{prefixo}_{ano}"):
            with z.open(nome) as f:
                return pd.read_csv(f, sep=";", encoding="latin-1", dtype=str, on_bad_lines="skip")
    return None


def _buscar_conta(df: pd.DataFrame, padrao: str) -> float | None:
    for _, row in df.iterrows():
        cd_conta = str(row.get("CD_CONTA", "")).strip()
        if re.match(padrao, cd_conta):
            try:
                return float(row.get("VL_CONTA", 0))
            except (ValueError, TypeError):
                pass
    return None
