from __future__ import annotations

import asyncio
import hashlib
import logging
import re
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import List, Optional, Tuple

import httpx

from ..config import settings
from ..models.raw import RawDocument, RawOffer

logger = logging.getLogger(__name__)

BASE_SRE = "https://web.cvm.gov.br/sre-publico-cvm/rest/sitePublico"
DOWNLOAD_SRE = "https://web.cvm.gov.br/sre-publico-cvm/rest/download"

PALAVRAS_RF = {
    "debentur", "debenture", "debênture", "debêntures",
    "cri", "recebíveis imobiliários",
    "cra", "recebíveis do agronegócio", "recebiveis do agronegocio",
    "cdb", "lci", "lca",
    "letra financeira", "nota comercial", "nota promissoria",
    "cédula de produto rural", "cedula de produto rural",
    "outros títulos de securitização", "outros titulos de securitizacao",
    "fii", "fip", "fiagro", "fidc", "fif",
    "cotas de fundos de infra",
}

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
}


def _parse_brl(valor: str) -> Optional[float]:
    if not valor:
        return None
    try:
        v = float(valor.replace(".", "").replace(",", ".").strip())
        if v == 0:
            return None
        return round(v / 1_000_000, 2)
    except (ValueError, AttributeError):
        return None


def _extrair_taxa(campos: list) -> str:
    for c in campos:
        nome = (c.get("campoNome") or "").lower()
        if any(k in nome for k in ["rentabilidade", "remuneracao", "taxa", "juros"]):
            return str(c.get("campoValor", ""))
    return ""


def _extrair_indexador(campos: list) -> str:
    for c in campos:
        nome = (c.get("campoNome") or "").lower()
        if any(k in nome for k in ["indexador", "indicador"]):
            return str(c.get("campoValor", ""))
    idx_texto = _extrair_taxa(campos).lower()
    for k in ["ipca", "cdi", "selic", "igpm", "prefixado", "pre"]:
        if k in idx_texto:
            return k
    return ""


def _extrair_prazo(campos: list) -> str:
    for c in campos:
        nome = (c.get("campoNome") or "").lower()
        if any(k in nome for k in ["prazo", "vencimento", "maturidade"]):
            return str(c.get("campoValor", ""))
    return ""


def _extrair_garantia(campos: list) -> str:
    for c in campos:
        nome = (c.get("campoNome") or "").lower()
        if "garant" in nome:
            return str(c.get("campoValor", ""))
    return ""


def _extrair_prazo_reserva(cronograma: dict) -> Optional[int]:
    if not cronograma:
        return None
    registros = cronograma.get("registros") or (cronograma if isinstance(cronograma, list) else [])
    if not isinstance(registros, list) or not registros:
        return None

    data_inicio = None
    data_fim = None

    for reg in registros:
        evento = (reg.get("evento") or reg.get("nomeEvento") or "").lower()
        data = reg.get("data") or reg.get("dataEvento") or ""
        if "reserva" in evento:
            if "inicio" in evento or "início" in evento:
                data_inicio = _parse_date_br(data)
            elif "fim" in evento or "final" in evento or "encerramento" in evento:
                data_fim = _parse_date_br(data)

    if data_inicio and data_fim:
        try:
            d1 = datetime.strptime(data_inicio, "%Y-%m-%d").date()
            d2 = datetime.strptime(data_fim, "%Y-%m-%d").date()
            return (d2 - d1).days
        except (ValueError, TypeError):
            return None

    datas_reserva = []
    for reg in registros:
        evento = (reg.get("evento") or reg.get("nomeEvento") or "").lower()
        data = reg.get("data") or reg.get("dataEvento") or ""
        if "reserva" in evento or "subscricao" in evento:
            d = _parse_date_br(data)
            if d:
                datas_reserva.append(d)

    if len(datas_reserva) >= 2:
        datas_reserva = sorted(set(datas_reserva))
        try:
            d1 = datetime.strptime(datas_reserva[0], "%Y-%m-%d").date()
            d2 = datetime.strptime(datas_reserva[-1], "%Y-%m-%d").date()
            return (d2 - d1).days
        except (ValueError, TypeError):
            return None

    return None


def _parse_date_br(valor: str) -> str:
    if not valor:
        return ""
    valor = valor.strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}$", valor):
        return valor
    m = re.match(r"^(\d{2})/(\d{2})/(\d{4})$", valor)
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    return valor


from ..analytics.produto_map import normalizar_produto as _normalizar_produto


def _eh_produto_rf(nome_valor_mobiliario: str) -> bool:
    nome = nome_valor_mobiliario.lower().strip()
    return any(k in nome for k in PALAVRAS_RF)


class CVMSRECollector:
    name = "cvm_sre"

    def __init__(self):
        self.pdf_dir = Path(settings.PDF_STORAGE_PATH)
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(120.0, connect=15.0),
                headers=HEADERS,
                follow_redirects=True,
            )
        return self._client

    async def collect(
        self,
        data_inicio: Optional[date] = None,
        **kwargs,
    ) -> Tuple[List[RawOffer], List[RawDocument]]:
        if not data_inicio:
            data_inicio = date.today() - timedelta(days=settings.DATE_LOOKBACK_DAYS)

        client = await self._get_client()

        janelas = [settings.DATE_LOOKBACK_DAYS, 60, 90, 180, 365]
        ofertas_info: List[tuple[str, str]] = []
        for dias in janelas:
            if ofertas_info:
                break
            data_busca = date.today() - timedelta(days=dias)
            ofertas_info = await self._buscar_ids_rf(client, data_busca)
            if ofertas_info:
                if dias > janelas[0]:
                    logger.info(f"[CVM-SRE] Ampliado para {dias}d — {len(ofertas_info)} ofertas")
                break
            logger.info(f"[CVM-SRE] Janela {dias}d: 0 ofertas, ampliando...")

        if not ofertas_info:
            logger.info("[CVM-SRE] Nenhuma oferta RF encontrada (janela max 365d)")
            return [], []

        logger.info(f"[CVM-SRE] {len(ofertas_info)} ofertas RF a processar")

        sem = asyncio.Semaphore(5)
        tasks = [self._processar_id(client, rid, emissor, sem) for (rid, emissor) in ofertas_info]
        resultados = await asyncio.gather(*tasks, return_exceptions=True)

        ofertas: List[RawOffer] = []
        documentos: List[RawDocument] = []
        for r in resultados:
            if isinstance(r, Exception):
                continue
            o, d = r
            if o:
                ofertas.append(o)
            if d:
                documentos.extend(d)

        logger.info(
            f"[CVM-SRE] {len(ofertas)} ofertas, {len(documentos)} documentos"
        )
        return ofertas, documentos

    async def _buscar_ids_rf(
        self, client: httpx.AsyncClient, data_inicio: date
    ) -> List[tuple[str, str]]:
        resultados: List[tuple[str, str]] = []
        pagina = 1
        data_fim = date.today()

        payload = {
            "periodoCriacaoProcesso": {
                "de": data_inicio.strftime("%d/%m/%Y"),
                "ate": data_fim.strftime("%d/%m/%Y"),
            },
            "opa": False,
            "tipoOferta": "OFERTA_REGULAR",
            "modalidade": "TODAS",
            "direcaoOrdenacao": "DESC",
            "colunaOrdenacao": "data",
            "tamanhoPagina": "200",
        }

        while True:
            payload["pagina"] = pagina
            try:
                resp = await client.post(
                    f"{BASE_SRE}/pesquisar/detalhado",
                    json=payload,
                    timeout=120.0,
                )
                if resp.status_code != 200:
                    logger.warning(
                        f"[CVM-SRE] Busca página {pagina}: HTTP {resp.status_code}"
                    )
                    break
                data = resp.json()
                registros = data.get("registros", [])
                for r in registros:
                    nome = r.get("nomeValorMobiliario", "")
                    if _eh_produto_rf(nome):
                        emissor = r.get("nomeEmissor", "") or r.get("razaoSocialFundoAssociado", "") or ""
                        resultados.append((r["idRequerimento"], emissor))

                total_paginas = data.get("totalPaginas", 0)
                if pagina >= total_paginas:
                    break
                pagina += 1
                await asyncio.sleep(0.3)
            except httpx.TimeoutException:
                logger.warning(f"[CVM-SRE] Timeout na página {pagina}")
                break
            except Exception as e:
                logger.warning(f"[CVM-SRE] Erro na página {pagina}: {e}")
                break

        return resultados

    async def _processar_id(
        self,
        client: httpx.AsyncClient,
        rid: str,
        emissor: str,
        sem: asyncio.Semaphore,
    ) -> Tuple[Optional[RawOffer], List[RawDocument]]:
        async with sem:
            try:
                resp = await client.get(
                    f"{BASE_SRE}/pesquisar/requerimento/{rid}",
                    timeout=30.0,
                )
                if resp.status_code != 200:
                    return None, []
                detalhe = resp.json()
            except Exception as e:
                logger.debug(f"[CVM-SRE] Erro no detalhe {rid}: {e}")
                return None, []

            participantes = await self._buscar_participantes(client, rid, sem)
            inf_oferta = await self._buscar_inf_oferta(client, rid, sem)
            cronograma = await self._buscar_exploratorio(client, rid, "cronograma", sem)
            distribuicao = await self._buscar_exploratorio(client, rid, "distribuicao", sem)

            oferta = self._detalhe_para_oferta(
                detalhe, rid, emissor,
                participantes, inf_oferta, cronograma, distribuicao,
            )
            documentos = await self._buscar_documentos(client, detalhe, rid, sem)
            return oferta, documentos

    async def _buscar_participantes(
        self,
        client: httpx.AsyncClient,
        rid: str,
        sem: asyncio.Semaphore,
    ) -> dict:
        try:
            resp = await client.get(
                f"{BASE_SRE}/pesquisar/participantes/{rid}",
                timeout=15.0,
            )
            if resp.status_code == 200:
                return resp.json()
        except Exception:
            pass
        return {}

    async def _buscar_inf_oferta(
        self,
        client: httpx.AsyncClient,
        rid: str,
        sem: asyncio.Semaphore,
    ) -> dict:
        try:
            resp = await client.get(
                f"{BASE_SRE}/pesquisar/infOferta/{rid}",
                timeout=15.0,
            )
            if resp.status_code == 200:
                return resp.json()
        except Exception:
            pass
        return {}

    async def _buscar_exploratorio(
        self,
        client: httpx.AsyncClient,
        rid: str,
        endpoint: str,
        sem: asyncio.Semaphore,
    ) -> dict:
        try:
            resp = await client.get(
                f"{BASE_SRE}/pesquisar/{endpoint}/{rid}",
                timeout=10.0,
            )
            if resp.status_code == 200:
                return resp.json()
        except Exception:
            pass
        return {}

    def _detalhe_para_oferta(
        self, detalhe: dict, rid: str, emissor_nome: str = "",
        participantes: dict = None, inf_oferta: dict = None,
        cronograma: dict = None, distribuicao: dict = None,
    ) -> Optional[RawOffer]:
        ig = detalhe.get("informacoesGerais") or {}
        nome_produto = ig.get("nomeValorMobiliario", "")
        if not _eh_produto_rf(nome_produto):
            return None

        emissor = emissor_nome or ig.get("nomeTipoRequerimento", "")
        grupos = detalhe.get("grupos") or []
        campos = []
        valor_total = ig.get("valorTotalFinal") or ig.get("valorTotalInicial") or "0"
        for g in grupos:
            for s in g.get("series") or []:
                base = s.get("loteInicial", {}).get("loteBase", {})
                campos.extend(s.get("loteInicial", {}).get("camposCadastrados") or [])
                if not valor_total or valor_total == "0":
                    valor_total = base.get("valorTotal", "0")

        taxa = _extrair_taxa(campos)
        indexador = _extrair_indexador(campos)
        vencimento = _parse_date_br(_extrair_prazo(campos))
        garantia = _extrair_garantia(campos)

        coordenador = None
        rating = None
        metadata = {
            "id_requerimento": rid,
            "status": ig.get("status", ""),
            "tipo_oferta": detalhe.get("tipoOfertaRequerimento", ""),
            "registro_automatico": ig.get("automaticaSemBook", False),
            "data_registro": ig.get("data", ""),
            "numero_processo": ig.get("numeroProcesso", ""),
            "garantias": garantia,
            "is_taxa_estimada": False,
            "is_rating_estimado": False,
            "is_spread_estimado": False,
        }

        if participantes:
            partes = participantes if isinstance(participantes, list) else participantes.get("registros", [])
            for p in partes:
                funcao = (p.get("funcao") or "").lower()
                if "coordenador" in funcao:
                    coordenador = p.get("nomeParticipante", "")
                elif "rating" in funcao:
                    rating = p.get("valor", "")
            metadata["participantes"] = [
                {"nome": p.get("nomeParticipante", ""), "funcao": p.get("funcao", "")}
                for p in partes if p.get("nomeParticipante")
            ]

        if inf_oferta:
            if isinstance(inf_oferta, dict):
                metadata["taxa_final"] = inf_oferta.get("taxaFinal", "")
                metadata["demanda_total"] = inf_oferta.get("demandaTotal", "")
                metadata["percentual_colocado"] = inf_oferta.get("percentualColocado", "")
                metadata["investidores_institucionais"] = inf_oferta.get("qtdeInvestidoresInstitucionais", 0)
                metadata["investidores_varejo"] = inf_oferta.get("qtdeInvestidoresVarejo", 0)
                if not taxa:
                    taxa = inf_oferta.get("taxaFinal", "")
                if not rating:
                    rating = inf_oferta.get("rating", "")
                if not vencimento:
                    vencimento = _parse_date_br(inf_oferta.get("prazo", ""))
                if not garantia:
                    garantia = inf_oferta.get("garantia", "")
                    metadata["garantias"] = garantia

        if cronograma:
            metadata["cronograma"] = cronograma if isinstance(cronograma, dict) else {}
            prazo_reserva_dias = _extrair_prazo_reserva(cronograma)
            if prazo_reserva_dias is not None:
                metadata["prazo_reserva_dias"] = prazo_reserva_dias
        if distribuicao:
            metadata["distribuicao"] = distribuicao if isinstance(distribuicao, dict) else {}

        oferta = RawOffer(
            codigo=ig.get("numeroRegistro", "") or rid,
            emissor=emissor or ig.get("nomeTipoRequerimento", ""),
            produto=_normalizar_produto(nome_produto),
            indexador=indexador,
            taxa_raw=taxa,
            vencimento=vencimento,
            rating=rating,
            coordenador=coordenador,
            volume_mm=_parse_brl(valor_total),
            data_coleta=datetime.now(),
            fonte="cvm_sre",
            url_origem=f"{BASE_SRE}/pesquisar/requerimento/{rid}",
            metadata=metadata,
        )
        return oferta

    async def _buscar_documentos(
        self,
        client: httpx.AsyncClient,
        detalhe: dict,
        rid: str,
        sem: asyncio.Semaphore,
    ) -> List[RawDocument]:
        documentos: List[RawDocument] = []
        try:
            resp = await client.get(
                f"{BASE_SRE}/pesquisar/documentosPublicados/{rid}",
                timeout=30.0,
            )
            if resp.status_code == 200:
                docs_data = resp.json()
                for doc in docs_data.get("registros") or docs_data if isinstance(docs_data, list) else []:
                    uuid = doc.get("valor") or doc.get("idDocumento") or ""
                    nome = doc.get("nome", "")
                    if not uuid or not nome:
                        continue
                    url_download = f"{DOWNLOAD_SRE}/{uuid}"
                    caminho = await self._baixar_pdf(client, url_download, rid, nome, sem)
                    documentos.append(RawDocument(
                        url=url_download,
                        caminho_local=caminho,
                        tipo="documento_emissao",
                        emissor="",
                        codigo_oferta=rid,
                        data_documento=doc.get("data", ""),
                        fonte="cvm_sre",
                        metadata={"uuid": uuid, "nome_arquivo": nome, "id_requerimento": rid},
                    ))
        except Exception as e:
            logger.debug(f"[CVM-SRE] Erro docs {rid}: {e}")

        sre_docs = detalhe.get("sreDocumentos") or []
        for doc in sre_docs:
            uuid = doc.get("valor") or doc.get("uuid") or ""
            nome = doc.get("nome", doc.get("nomeDocumento", ""))
            if not uuid or not nome:
                continue
            url_download = f"{DOWNLOAD_SRE}/{uuid}"
            caminho = await self._baixar_pdf(client, url_download, rid, nome, sem)
            documentos.append(RawDocument(
                url=url_download,
                caminho_local=caminho,
                tipo="documento_emissao",
                emissor="",
                codigo_oferta=rid,
                data_documento=doc.get("data", ""),
                fonte="cvm_sre",
                metadata={"uuid": uuid, "nome_arquivo": nome, "id_requerimento": rid},
            ))

        return documentos

    async def _baixar_pdf(
        self,
        client: httpx.AsyncClient,
        url: str,
        rid: str,
        nome_arquivo: str,
        sem: asyncio.Semaphore,
    ) -> Optional[str]:
        slug = re.sub(r"[^a-zA-Z0-9]", "_", nome_arquivo.lower())[:40]
        h = hashlib.md5(url.encode(), usedforsecurity=False).hexdigest()[:12]
        caminho = self.pdf_dir / f"sre_{rid}_{slug}_{h}.pdf"
        if caminho.exists():
            return str(caminho)

        try:
            resp = await client.get(url, timeout=60.0, follow_redirects=True)
            if resp.status_code == 200 and len(resp.content) > 100:
                self.pdf_dir.mkdir(parents=True, exist_ok=True)
                caminho.write_bytes(resp.content)
                logger.info(f"[CVM-SRE] PDF: {caminho.name} ({len(resp.content)//1024} KB)")
                return str(caminho)
        except Exception as e:
            logger.debug(f"[CVM-SRE] Falha PDF {url}: {e}")
        return None

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        if self._client and not self._client.is_closed:
            await self._client.aclose()
