from __future__ import annotations

import csv
import io
import logging
import re
import zipfile
from dataclasses import dataclass
from html.parser import HTMLParser
from io import StringIO
from pathlib import Path
from typing import Iterable

from src.config import settings

from ..models.raw import RawOffer

logger = logging.getLogger(__name__)

B3_FIIS_LISTADOS_URL = settings.b3_fii_list_url
CVM_PACKAGE_SHOW_URL = settings.CVM_CKAN_API_URL
FUNDAMENTUS_FII_DETALHES_URL = settings.fundamentus_detalhes_url
FUNDAMENTUS_FII_RESULTADO_URL = settings.fundamentus_resultado_url


@dataclass(frozen=True)
class IndicadorFII:
    ticker: str
    nome: str | None = None
    segmento_fii: str | None = None
    patrimonio_mm: float | None = None
    dividend_yield: float | None = None
    p_vp: float | None = None
    liquidez_diaria_mm: float | None = None
    preco_tela: float | None = None
    tipo_gestao: str | None = None
    prazo_duracao: str | None = None
    condominio: str | None = None
    publico_alvo: str | None = None
    cnpj_fundo: str | None = None
    cnpj_administrador: str | None = None
    resultado_gerencial: float | None = None
    rentabilidade_periodo: float | None = None
    valor_patrimonial: float | None = None
    data_competencia: str | None = None
    fonte: str = "local"
    fontes: dict[str, str] | None = None


class _TabelaHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._em_celula = False
        self._celula = []
        self._linha = []
        self.linhas: list[list[str]] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag in {"td", "th"}:
            self._em_celula = True
            self._celula = []

    def handle_data(self, data: str) -> None:
        if self._em_celula:
            self._celula.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag in {"td", "th"} and self._em_celula:
            self._linha.append(_limpar_texto(" ".join(self._celula)))
            self._em_celula = False
        elif tag == "tr":
            if any(c for c in self._linha):
                self.linhas.append(self._linha)
            self._linha = []


def carregar_indicadores_fii(caminho: str | Path) -> dict[str, IndicadorFII]:
    caminho = Path(caminho)
    if not caminho.exists():
        logger.warning("[FII] Arquivo de indicadores nao encontrado: %s", caminho)
        return {}

    texto = caminho.read_text(encoding="utf-8")
    if caminho.suffix.lower() in {".html", ".htm"}:
        return parse_indicadores_fii_html(texto)
    if caminho.suffix.lower() == ".csv":
        return parse_indicadores_fii_csv(texto)

    logger.warning("[FII] Formato de indicadores nao suportado: %s", caminho.suffix)
    return {}


async def coletar_indicadores_fii_fontes_oficiais(
    tickers: Iterable[str] | None = None,
    *,
    timeout: float | None = None,
) -> dict[str, IndicadorFII]:
    timeout = timeout or settings.FUNDAMENTUS_TIMEOUT
    """Coleta fontes reais e preserva a origem por campo."""
    import httpx

    indicadores: dict[str, IndicadorFII] = {}
    tickers_normalizados = sorted(
        {_normalizar_ticker(t) for t in (tickers or []) if _normalizar_ticker(t)}
    )
    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
        try:
            resp = await client.get(B3_FIIS_LISTADOS_URL)
            resp.raise_for_status()
            for ticker in parse_b3_fiis_listados(resp.text):
                indicadores[ticker] = _merge_indicador(
                    indicadores.get(ticker),
                    IndicadorFII(
                        ticker=ticker,
                        fonte="b3_fiis_listados",
                        fontes={"ticker": "b3_fiis_listados"},
                    ),
                )
        except Exception as e:
            logger.warning("[FII] Falha ao coletar lista B3: %s", e)

        for dataset_id in (settings.CVM_FIE_MEDIDAS_DATASET, settings.CVM_FII_INF_MENSAL_DATASET, settings.CVM_ADM_FII_CAD_DATASET):
            try:
                recursos = await _cvm_recursos_dataset(client, dataset_id)
                recurso_url = _ultimo_recurso_tabular(recursos)
                if not recurso_url:
                    continue
                recurso_resp = await client.get(recurso_url)
                recurso_resp.raise_for_status()
                for csv_texto in _extrair_csvs_recurso(recurso_resp.content, recurso_url):
                    for ticker, indicador in parse_indicadores_fii_csv(
                        csv_texto,
                        fonte=f"cvm:{dataset_id}",
                    ).items():
                        indicadores[ticker] = _merge_indicador(
                            indicadores.get(ticker),
                            indicador,
                        )
            except Exception as e:
                logger.warning("[FII] Falha ao coletar CVM %s: %s", dataset_id, e)

        try:
            fundamentus_lista = await _coletar_fundamentus_lista(client)
            for ticker, indicador in fundamentus_lista.items():
                indicadores[ticker] = _merge_indicador(indicadores.get(ticker), indicador)
        except Exception as e:
            logger.warning("[FII] Falha ao coletar lista Fundamentus: %s", e)

        if tickers_normalizados:
            try:
                fundamentus = await _coletar_fundamentus_indicadores(client, tickers_normalizados)
                for ticker, indicador in fundamentus.items():
                    indicadores[ticker] = _merge_indicador(indicadores.get(ticker), indicador)
            except Exception as e:
                logger.warning("[FII] Falha ao coletar detalhes Fundamentus: %s", e)

    return indicadores


def parse_indicadores_fii_html(html: str) -> dict[str, IndicadorFII]:
    parser = _TabelaHTMLParser()
    parser.feed(html)
    return _parse_linhas(parser.linhas)


def parse_indicadores_fii_csv(csv_texto: str, fonte: str = "local") -> dict[str, IndicadorFII]:
    amostra = csv_texto[:4096]
    try:
        dialect = csv.Sniffer().sniff(amostra, delimiters=",;|\t")
    except csv.Error:
        dialect = csv.excel
    leitor = csv.reader(StringIO(csv_texto), dialect)
    return _parse_linhas(list(leitor), fonte=fonte)


def parse_b3_fiis_listados(html: str) -> set[str]:
    return set(re.findall(r"\b[A-Z]{4}11\b", html.upper()))


def parse_fundamentus_fii(html: str, ticker: str) -> IndicadorFII | None:
    texto = _html_para_texto(html)
    ticker = _normalizar_ticker(ticker)
    if not ticker or ticker not in texto.upper():
        return None

    segmento = _extrair_rotulo(texto, "Segmento")
    patrimonio_mm = _parse_monetario_mm(_extrair_rotulo(texto, "Patrimônio Líquido"))
    dividend_yield = _parse_percentual(_extrair_rotulo(texto, "Dividend Yield"))
    p_vp = _parse_decimal(_extrair_rotulo(texto, "P/VP"))
    preco = _parse_decimal(_extrair_rotulo(texto, "Cotação"))
    fonte = "fundamentus:fii"
    return IndicadorFII(
        ticker=ticker,
        segmento_fii=segmento,
        patrimonio_mm=patrimonio_mm,
        dividend_yield=dividend_yield,
        p_vp=p_vp,
        preco_tela=preco,
        fonte=fonte,
        fontes=_fontes_campos(
            fonte,
            segmento_fii=segmento,
            patrimonio_mm=patrimonio_mm,
            dividend_yield=dividend_yield,
            p_vp=p_vp,
            preco_tela=preco,
        ),
    )


def parse_fundamentus_fii_resultado(html: str) -> dict[str, IndicadorFII]:
    parser = _TabelaHTMLParser()
    parser.feed(html)
    linhas = parser.linhas
    if not linhas:
        return {}
    cabecalho_idx = _achar_cabecalho(linhas)
    if cabecalho_idx is None:
        return {}
    cabecalho = [_normalizar_coluna(c) for c in linhas[cabecalho_idx]]
    resultado: dict[str, IndicadorFII] = {}
    for linha in linhas[cabecalho_idx + 1:]:
        valores = {cabecalho[i]: linha[i] for i in range(min(len(cabecalho), len(linha)))}
        ticker = _normalizar_ticker(_get_col(valores, "papel", "ticker", "codigo"))
        if not ticker:
            continue
        nome = _get_col(valores, "nome", "denominacao", "denominacao_social", "fundo", "fund_name", "nome_fundo")
        segmento = _get_col(valores, "segmento")
        patrimonio_mm = _parse_monetario_mm(_get_col(valores, "patrim_liq", "patrimonio_liquido", "valor_de_mercado"))
        dividend_yield = _parse_percentual(_get_col(valores, "dividend_yield", "div_yield"))
        p_vp = _parse_decimal(_get_col(valores, "p_vp", "p/vp"))
        liquidez_diaria_mm = _parse_monetario_mm(_get_col(valores, "liquidez"))
        preco_tela = _parse_decimal(_get_col(valores, "cotacao"))
        tipo_gestao = _get_col(valores, "tipo_gestao")
        prazo_duracao = _get_col(valores, "prazo")
        publico_alvo = _get_col(valores, "publico_alvo")
        fonte = "fundamentus:fii_resultado"
        resultado[ticker] = IndicadorFII(
            ticker=ticker,
            nome=nome,
            segmento_fii=segmento,
            patrimonio_mm=patrimonio_mm,
            dividend_yield=dividend_yield,
            p_vp=p_vp,
            liquidez_diaria_mm=liquidez_diaria_mm,
            preco_tela=preco_tela,
            tipo_gestao=tipo_gestao,
            prazo_duracao=prazo_duracao,
            publico_alvo=publico_alvo,
            fonte=fonte,
            fontes=_fontes_campos(
                fonte,
                segmento_fii=segmento,
                patrimonio_mm=patrimonio_mm,
                dividend_yield=dividend_yield,
                p_vp=p_vp,
                liquidez_diaria_mm=liquidez_diaria_mm,
                preco_tela=preco_tela,
            ),
        )
    return resultado


def _normalizar_texto(valor: str | None) -> str:
    return re.sub(r"\s+", " ", str(valor or "").strip().upper())


def enriquecer_ofertas_fii(
    ofertas: Iterable[RawOffer],
    indicadores: dict[str, IndicadorFII],
) -> list[RawOffer]:
    nome_para_ticker: dict[str, str] = {}
    for ticker, ind in indicadores.items():
        nome = ind.nome
        if nome:
            chave = _normalizar_texto(nome)
            if chave:
                nome_para_ticker[chave] = ticker

    enriquecidas = []
    for oferta in ofertas:
        metadata = dict(oferta.metadata or {})
        ticker = _ticker_da_oferta(oferta, metadata)

        if not ticker and nome_para_ticker:
            emissor = _normalizar_texto(oferta.emissor)
            if emissor:
                match = nome_para_ticker.get(emissor)
                if not match:
                    for nome_chave, tk in nome_para_ticker.items():
                        if emissor in nome_chave or nome_chave in emissor:
                            match = tk
                            break
                if match:
                    ticker = match
                    metadata["ticker"] = ticker

        indicador = indicadores.get(ticker)
        if indicador and _is_fii(oferta, metadata):
            metadata.setdefault("ticker", indicador.ticker)
            _setdefault(metadata, "segmento_fii", indicador.segmento_fii)
            _setdefault(metadata, "patrimonio_mm", indicador.patrimonio_mm)
            _setdefault(metadata, "dividend_yield", indicador.dividend_yield)
            _setdefault(metadata, "p_vp", indicador.p_vp)
            _setdefault(metadata, "liquidez_diaria_mm", indicador.liquidez_diaria_mm)
            _setdefault(metadata, "preco_tela", indicador.preco_tela)
            _setdefault(metadata, "tipo_gestao", indicador.tipo_gestao)
            _setdefault(metadata, "prazo_duracao", indicador.prazo_duracao)
            _setdefault(metadata, "condominio", indicador.condominio)
            _setdefault(metadata, "publico_alvo", indicador.publico_alvo)
            _setdefault(metadata, "cnpj_fundo", indicador.cnpj_fundo)
            _setdefault(metadata, "cnpj_administrador", indicador.cnpj_administrador)
            _setdefault(metadata, "resultado_gerencial", indicador.resultado_gerencial)
            _setdefault(metadata, "rentabilidade_periodo", indicador.rentabilidade_periodo)
            _setdefault(metadata, "valor_patrimonial", indicador.valor_patrimonial)
            _setdefault(metadata, "data_competencia", indicador.data_competencia)
            metadata.setdefault("fonte_indicadores_fii", indicador.fonte)
            if indicador.fontes:
                fontes = dict(metadata.get("fontes_indicadores_fii") or {})
                fontes.update(indicador.fontes)
                metadata["fontes_indicadores_fii"] = fontes
            oferta.metadata = metadata
        elif _is_fii(oferta, metadata) and not ticker:
            lacunas = dict(metadata.get("lacuna_motivos") or {})
            for campo in ["ticker", "dividend_yield", "p_vp", "patrimonio_mm", "preco_tela"]:
                lacunas.setdefault(campo, "ticker nao observado em documento oficial ou B3")
            metadata["lacuna_motivos"] = lacunas
            oferta.metadata = metadata
        enriquecidas.append(oferta)
    return enriquecidas


def mesclar_indicadores_fii(
    fallback: IndicadorFII | None,
    preferencial: IndicadorFII | None,
) -> IndicadorFII | None:
    """Mescla indicadores mantendo a fonte preferencial nos campos preenchidos."""
    if fallback is None:
        return preferencial
    if preferencial is None:
        return fallback
    return _merge_indicador(fallback, preferencial)


def _parse_linhas(linhas: list[list[str]], fonte: str = "local") -> dict[str, IndicadorFII]:
    if not linhas:
        return {}

    cabecalho_idx = _achar_cabecalho(linhas)
    if cabecalho_idx is None:
        return {}

    cabecalho = [_normalizar_coluna(c) for c in linhas[cabecalho_idx]]
    resultado: dict[str, IndicadorFII] = {}

    for linha in linhas[cabecalho_idx + 1:]:
        if not any(linha):
            continue
        valores = {cabecalho[i]: linha[i] for i in range(min(len(cabecalho), len(linha)))}
        ticker = _normalizar_ticker(
            _get_col(valores, "ticker", "codigo", "fundo", "papel", "cod_negociacao")
        )
        if not ticker:
            continue
        nome = _get_col(valores, "nome", "denominacao", "denominacao_social", "fundo",
                         "fund_name", "nm_fundo", "fundos", "nome_fundo")
        segmento_fii = _get_col(valores, "segmento", "setor", "segmento_fii", "segmento_atuacao")
        patrimonio_mm = _parse_monetario_mm(
            _get_col(
                valores,
                "patrimonio",
                "patrimonio_liquido",
                "pl",
                "vl_patrim_liq",
                "vl_patrimonio_liquido",
                "equity",
            )
        )
        dividend_yield = _parse_percentual(
            _get_col(valores, "dividend_yield", "dy", "yield", "dividend_yield_12m")
        )
        p_vp = _parse_decimal(_get_col(valores, "p_vp", "p/vp", "pvp", "price_to_nav", "prc_vp"))
        liquidez_diaria_mm = _parse_monetario_mm(
            _get_col(valores, "liquidez", "liquidez_diaria", "volume_medio", "average_volume")
        )
        preco_tela = _parse_decimal(_get_col(valores, "preco", "preco_atual", "cotacao", "price"))
        tipo_gestao = _get_col(valores, "tipo_gestao", "tipo_gestão", "tipo_gest", "gestao", "gestão")
        prazo_duracao = _get_col(valores, "prazo_duracao", "prazo", "prazo_de_duracao", "duracao")
        condominio = _get_col(valores, "condominio", "tipo_condominio", "cond")
        publico_alvo = _get_col(valores, "publico_alvo", "público_alvo", "publico_alvo_investidor")
        cnpj_fundo = _get_col(valores, "cnpj_fundo", "cnpj", "cnpj_do_fundo", "cpf_cnpj_fundo")
        cnpj_administrador = _get_col(valores, "cnpj_administrador", "cnpj_admin", "cnpj_do_administrador")
        resultado_gerencial = _parse_decimal(_get_col(valores, "resultado_gerencial", "resultado_do_periodo"))
        rentabilidade_periodo = _parse_percentual(_get_col(valores, "rentabilidade_periodo", "rentabilidade"))
        valor_patrimonial = _parse_decimal(_get_col(valores, "valor_patrimonial", "vl_patrimonio", "valor_patrimonio_liquido"))
        data_competencia = _get_col(valores, "data_competencia", "data_referencia", "dt_compet", "dt_ref", "data_base")
        fonte_linha = _get_col(valores, "fonte", "source") or fonte
        resultado[ticker] = IndicadorFII(
            ticker=ticker,
            nome=nome,
            segmento_fii=segmento_fii,
            patrimonio_mm=patrimonio_mm,
            dividend_yield=dividend_yield,
            p_vp=p_vp,
            liquidez_diaria_mm=liquidez_diaria_mm,
            preco_tela=preco_tela,
            tipo_gestao=tipo_gestao,
            prazo_duracao=prazo_duracao,
            condominio=condominio,
            publico_alvo=publico_alvo,
            cnpj_fundo=cnpj_fundo,
            cnpj_administrador=cnpj_administrador,
            resultado_gerencial=resultado_gerencial,
            rentabilidade_periodo=rentabilidade_periodo,
            valor_patrimonial=valor_patrimonial,
            data_competencia=data_competencia,
            fonte=fonte_linha,
            fontes=_fontes_campos(
                fonte_linha,
                segmento_fii=segmento_fii,
                patrimonio_mm=patrimonio_mm,
                dividend_yield=dividend_yield,
                p_vp=p_vp,
                liquidez_diaria_mm=liquidez_diaria_mm,
                preco_tela=preco_tela,
                tipo_gestao=tipo_gestao,
                prazo_duracao=prazo_duracao,
                condominio=condominio,
                publico_alvo=publico_alvo,
                cnpj_fundo=cnpj_fundo,
                resultado_gerencial=resultado_gerencial,
                rentabilidade_periodo=rentabilidade_periodo,
                valor_patrimonial=valor_patrimonial,
                data_competencia=data_competencia,
            ),
        )

    return resultado


def _achar_cabecalho(linhas: list[list[str]]) -> int | None:
    for i, linha in enumerate(linhas[:10]):
        normalizada = {_normalizar_coluna(c) for c in linha}
        if normalizada & {"ticker", "codigo", "fundo", "papel", "cod_negociacao"}:
            return i
    return None


def _get_col(valores: dict[str, str], *nomes: str) -> str | None:
    for nome in nomes:
        valor = valores.get(_normalizar_coluna(nome))
        if valor not in (None, ""):
            return valor
    return None


def _normalizar_coluna(valor: str) -> str:
    valor = _limpar_texto(valor).lower()
    valor = valor.replace("%", "").replace("/", "_")
    valor = re.sub(r"[^a-z0-9_]+", "_", valor)
    return re.sub(r"_+", "_", valor).strip("_")


def _limpar_texto(valor: str | None) -> str:
    return " ".join(str(valor or "").replace("\xa0", " ").split())


def _normalizar_ticker(valor: str | None) -> str:
    texto = _limpar_texto(valor).upper()
    match = re.search(r"\b[A-Z]{4}11\b", texto)
    return match.group(0) if match else ""


def _parse_percentual(valor: str | None) -> float | None:
    numero = _parse_decimal(valor)
    if numero is None:
        return None
    return numero / 100 if numero > 1 else numero


def _parse_monetario_mm(valor: str | None) -> float | None:
    texto = _limpar_texto(valor).lower()
    numero = _parse_decimal(texto)
    if numero is None:
        return None
    if "bi" in texto or "bilh" in texto:
        return numero * 1000
    if "mi" in texto or "milh" in texto:
        return numero
    return numero / 1_000_000 if numero > 100_000 else numero


def _parse_decimal(valor: str | None) -> float | None:
    texto = _limpar_texto(valor)
    if not texto or texto in {"-", "n/a", "N/A"}:
        return None

    match = re.search(r"-?\d+(?:[.,]\d+)?", texto.replace(".", "").replace(",", "."))
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


class _TextoHTMLParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.partes: list[str] = []

    def handle_data(self, data: str) -> None:
        texto = _limpar_texto(data)
        if texto:
            self.partes.append(texto)


def _html_para_texto(html: str) -> str:
    parser = _TextoHTMLParser()
    parser.feed(html)
    return " ".join(parser.partes)


def _extrair_rotulo(texto: str, rotulo: str) -> str | None:
    padrao = rf"{re.escape(rotulo)}\s*\??\s*(.+?)(?=\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇ][A-Za-zÁÉÍÓÚÂÊÔÃÕÇáéíóúâêôãõç/ ]{{2,}}\s*\?|$)"
    match = re.search(padrao, texto)
    if match:
        return match.group(1).strip()
    simples = re.search(rf"{re.escape(rotulo)}\s*\??\s*([^\n\r]+)", texto)
    return simples.group(1).strip() if simples else None


def _parse_float(valor) -> float | None:
    if valor is None:
        return None
    try:
        return float(valor)
    except (TypeError, ValueError):
        return None


def _is_fii(oferta: RawOffer, metadata: dict) -> bool:
    produto = str(oferta.produto or "").lower()
    return produto in {"fii", "cotas_de_fii", "cotas de fundo de investimento imobiliario"}


def _ticker_da_oferta(oferta: RawOffer, metadata: dict) -> str:
    return _normalizar_ticker(metadata.get("ticker"))


def _setdefault(metadata: dict, chave: str, valor) -> None:
    if valor is not None and metadata.get(chave) in (None, ""):
        metadata[chave] = valor


async def _cvm_recursos_dataset(client, dataset_id: str) -> list[dict]:
    resp = await client.get(CVM_PACKAGE_SHOW_URL, params={"id": dataset_id})
    resp.raise_for_status()
    payload = resp.json()
    if not payload.get("success"):
        return []
    return payload.get("result", {}).get("resources", [])


def _ultimo_recurso_tabular(recursos: list[dict]) -> str | None:
    tabulares = [
        r
        for r in recursos
        if str(r.get("format", "")).upper() in settings.FII_RESOURCE_FORMATS and r.get("url")
    ]
    if not tabulares:
        return None
    tabulares.sort(key=lambda r: r.get("last_modified") or r.get("created") or "", reverse=True)
    return tabulares[0]["url"]


def _extrair_csvs_recurso(conteudo: bytes, url: str) -> list[str]:
    if url.lower().endswith(".zip"):
        textos = []
        with zipfile.ZipFile(io.BytesIO(conteudo)) as arquivo:
            for nome in arquivo.namelist():
                if nome.lower().endswith(".csv"):
                    textos.append(arquivo.read(nome).decode("latin1"))
        return textos
    return [conteudo.decode("utf-8-sig", errors="replace")]


async def _coletar_fundamentus_indicadores(client, tickers: list[str]) -> dict[str, IndicadorFII]:
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "text/html,application/xhtml+xml",
    }
    resultado: dict[str, IndicadorFII] = {}
    for ticker in tickers:
        resp = await client.get(
            FUNDAMENTUS_FII_DETALHES_URL,
            params={"interface": "mobile", "papel": ticker},
            headers=headers,
        )
        resp.raise_for_status()
        indicador = parse_fundamentus_fii(resp.text, ticker)
        if indicador:
            resultado[ticker] = indicador
    return resultado


async def _coletar_fundamentus_lista(client) -> dict[str, IndicadorFII]:
    headers = {
        "User-Agent": "Mozilla/5.0",
        "Accept": "text/html,application/xhtml+xml",
    }
    resp = await client.get(FUNDAMENTUS_FII_RESULTADO_URL, headers=headers)
    resp.raise_for_status()
    return parse_fundamentus_fii_resultado(resp.text)


def _merge_indicador(atual: IndicadorFII | None, novo: IndicadorFII) -> IndicadorFII:
    if atual is None:
        return novo
    fontes = dict(atual.fontes or {})
    fontes.update(novo.fontes or {})
    return IndicadorFII(
        ticker=novo.ticker or atual.ticker,
        nome=novo.nome or atual.nome,
        segmento_fii=novo.segmento_fii or atual.segmento_fii,
        patrimonio_mm=novo.patrimonio_mm if novo.patrimonio_mm is not None else atual.patrimonio_mm,
        dividend_yield=novo.dividend_yield if novo.dividend_yield is not None else atual.dividend_yield,
        p_vp=novo.p_vp if novo.p_vp is not None else atual.p_vp,
        liquidez_diaria_mm=(
            novo.liquidez_diaria_mm if novo.liquidez_diaria_mm is not None else atual.liquidez_diaria_mm
        ),
        preco_tela=novo.preco_tela if novo.preco_tela is not None else atual.preco_tela,
        tipo_gestao=novo.tipo_gestao or atual.tipo_gestao,
        prazo_duracao=novo.prazo_duracao or atual.prazo_duracao,
        condominio=novo.condominio or atual.condominio,
        publico_alvo=novo.publico_alvo or atual.publico_alvo,
        cnpj_fundo=novo.cnpj_fundo or atual.cnpj_fundo,
        cnpj_administrador=novo.cnpj_administrador or atual.cnpj_administrador,
        resultado_gerencial=novo.resultado_gerencial if novo.resultado_gerencial is not None else atual.resultado_gerencial,
        rentabilidade_periodo=novo.rentabilidade_periodo if novo.rentabilidade_periodo is not None else atual.rentabilidade_periodo,
        valor_patrimonial=novo.valor_patrimonial if novo.valor_patrimonial is not None else atual.valor_patrimonial,
        data_competencia=novo.data_competencia or atual.data_competencia,
        fonte=novo.fonte if novo.fonte != "local" else atual.fonte,
        fontes=fontes,
    )


# _normalizar_texto movido para antes de _fontes_campos
def _fontes_campos(fonte: str, **campos) -> dict[str, str]:
    return {campo: fonte for campo, valor in campos.items() if valor is not None}
