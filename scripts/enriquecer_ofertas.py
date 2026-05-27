"""
enriquecer_ofertas.py

Script de enriquecimento em massa para TODAS as ofertas no banco.
Roda todas as fontes externas disponíveis e atualiza os dados.

Uso:
    python -m scripts.enriquecer_ofertas
    python main.py --enriquecer
    POST /enriquecer (API)
"""
from __future__ import annotations

import asyncio
import logging
import re
import sys
from collections import Counter

from src.db.engine import SessionLocal, init_db
from src.db.models import ExtracaoCampo, MacroDiaria, Oferta

logger = logging.getLogger(__name__)


def enriquecer_todas_ofertas(
    force: bool = False,
    incluir_jina: bool = False,
) -> dict:
    init_db()
    session = SessionLocal()
    try:
        query = session.query(Oferta)
        if not incluir_jina:
            query = query.filter(Oferta.codigo != "", Oferta.emissor != "")
        ofertas = query.all()
        total = len(ofertas)
        logger.info(f"[Enriquecer] {total} ofertas para processar")

        relatorio = {
            "total": total,
            "cnpj_enriquecidos": 0,
            "fii_cadastro_enriquecidos": 0,
            "fii_indicadores_enriquecidos": 0,
            "yahoo_enriquecidos": 0,
            "rating_agencies_enriquecidos": 0,
            "reconciliados": 0,
            "metadata_extraidos": 0,
            "complementos_gerados": 0,
            "dfp_enriquecidos": 0,
            "erros": [],
        }

        # ---------------------------------------------------------------- #
        # Passo 1: Extrair metadata_json → colunas Oferta                   #
        # ---------------------------------------------------------------- #
        logger.info("[Enriquecer] Passo 1: Extraindo metadata_json → colunas")
        for o in ofertas:
            meta = o.metadata_json if isinstance(o.metadata_json, dict) else {}
            if not meta:
                continue
            alterado = False
            for chave_meta, chave_coluna in _MAP_METADATA_PARA_COLUNA.items():
                valor = meta.get(chave_meta)
                if valor is not None and getattr(o, chave_coluna, None) is None:
                    try:
                        setattr(o, chave_coluna, valor)
                        alterado = True
                    except Exception:
                        pass
            if alterado:
                relatorio["metadata_extraidos"] += 1
        session.flush()

        # ---------------------------------------------------------------- #
        # Passo 2: CNPJ enrichment (BrasilAPI)                              #
        # ---------------------------------------------------------------- #
        logger.info("[Enriquecer] Passo 2: CNPJ enrichment")
        ofertas_sem_cnpj = [o for o in ofertas if not _tem_cnpj_preenchido(o)]
        if ofertas_sem_cnpj:
            try:
                from src.collectors.cnpj_publico import coletar_cnpjs_publicos, enriquecer_ofertas_com_cnpj_publico

                raw_ofertas = [_oferta_para_raw(o) for o in ofertas_sem_cnpj]
                cnpjs = await_async(coletar_cnpjs_publicos(raw_ofertas))
                if cnpjs:
                    enriquecidas = enriquecer_ofertas_com_cnpj_publico(raw_ofertas, cnpjs)
                    relatorio["cnpj_enriquecidos"] = len(enriquecidas)
                    for raw in enriquecidas:
                        o = session.query(Oferta).filter(Oferta.codigo == raw.codigo).first()
                        if o:
                            meta = dict(o.metadata_json or {})
                            for k, v in (raw.metadata or {}).items():
                                if v is not None:
                                    meta[k] = v
                            o.metadata_json = meta
                    session.flush()
            except Exception as e:
                logger.warning(f"[Enriquecer] CNPJ enrichment falhou: {e}")
                relatorio["erros"].append(f"cnpj: {e}")

        # ---------------------------------------------------------------- #
        # Passo 3: FII cadastro (CVM)                                       #
        # ---------------------------------------------------------------- #
        logger.info("[Enriquecer] Passo 3: FII cadastro")
        ofertas_fii = [o for o in ofertas if _is_fii_produto(o)]
        if ofertas_fii:
            try:
                from src.collectors.cvm_fii_cadastro import (
                    coletar_cadastro_fii_por_nomes,
                    enriquecer_ofertas_com_cadastro_fii,
                )

                nomes = list({o.emissor for o in ofertas_fii if o.emissor})
                if nomes:
                    raw_fii = [_oferta_para_raw(o) for o in ofertas_fii]
                    cadastros = await_async(coletar_cadastro_fii_por_nomes(nomes))
                    if cadastros:
                        enriquecidas = enriquecer_ofertas_com_cadastro_fii(raw_fii, cadastros)
                        relatorio["fii_cadastro_enriquecidos"] = len(enriquecidas)
                        for raw in enriquecidas:
                            o = session.query(Oferta).filter(Oferta.codigo == raw.codigo).first()
                            if o:
                                meta = dict(o.metadata_json or {})
                                for k, v in (raw.metadata or {}).items():
                                    if v is not None:
                                        meta[k] = v
                                o.metadata_json = meta
                        session.flush()
            except Exception as e:
                logger.warning(f"[Enriquecer] FII cadastro falhou: {e}")
                relatorio["erros"].append(f"fii_cadastro: {e}")

        # ---------------------------------------------------------------- #
        # Passo 3b: Emissor name → ticker mapping (pipeline FII)           #
        # ---------------------------------------------------------------- #
        if ofertas_fii:
            try:
                import json
                from pathlib import Path
                from src.config import settings as cfg
                base_dir = Path(__file__).resolve().parent.parent
                map_path = base_dir / cfg.FII_EMISSOR_TICKER_MAP_PATH
                name_path = base_dir / cfg.FII_NAME_TICKER_MAP_PATH
                emissor_ticker = {}
                if map_path.exists():
                    emissor_ticker = json.loads(map_path.read_text(encoding="utf-8"))
                name_list = []
                if name_path.exists():
                    data_raw = json.loads(name_path.read_text(encoding="utf-8"))
                    name_list = data_raw if isinstance(data_raw, list) else []
                    if isinstance(data_raw, dict):
                        name_list = [{"ticker": k, **v} for k, v in data_raw.items()]
                count = 0
                for o in ofertas_fii:
                    meta = dict(o.metadata_json or {})
                    if meta.get("ticker"):
                        continue
                    ticker = None
                    emissor = o.emissor or ""
                    if emissor in emissor_ticker:
                        ticker = emissor_ticker[emissor]
                    if not ticker and emissor and name_list:
                        emissor_lower = emissor.lower().strip()
                        for entry in name_list:
                            tk = entry.get("ticker", "")
                            nome_canon = (entry.get("canonical") or entry.get("longName") or entry.get("shortName") or "").lower().strip()
                            if emissor_lower == nome_canon or emissor_lower in nome_canon or nome_canon in emissor_lower:
                                ticker = tk
                                break
                    if ticker:
                        meta["ticker"] = ticker
                        o.metadata_json = meta
                        count += 1
                if count:
                    session.flush()
                    logger.info(f"[Enriquecer] Passo 3b: {count} ofertas com ticker mapeado (emissor_map={len(emissor_ticker)}, name_map={len(name_list)})")
            except Exception as e:
                logger.warning(f"[Enriquecer] Passo 3b (emissor→ticker) falhou: {e}")

        # ---------------------------------------------------------------- #
        # Passo 4: FII indicators (B3 + CVM datasets + Fundamentus)         #
        # ---------------------------------------------------------------- #
        logger.info("[Enriquecer] Passo 4: FII indicadores financeiros")
        if ofertas_fii:
            try:
                from src.collectors.fii_indicadores import (
                    IndicadorFII,
                    coletar_indicadores_fii_fontes_oficiais,
                    enriquecer_ofertas_fii,
                )

                raw_fii = [_oferta_para_raw(o) for o in ofertas_fii]
                tickers_conhecidos = []
                for o in ofertas_fii:
                    meta = o.metadata_json if isinstance(o.metadata_json, dict) else {}
                    ticker = (meta.get("ticker") or "").strip().upper()
                    if ticker and ticker not in tickers_conhecidos:
                        tickers_conhecidos.append(ticker)

                indicadores = await_async(
                    coletar_indicadores_fii_fontes_oficiais(tickers=tickers_conhecidos or None)
                )
                if indicadores:
                    enriquecidas = enriquecer_ofertas_fii(raw_fii, indicadores)
                    relatorio["fii_indicadores_enriquecidos"] = len(enriquecidas)
                    for raw_obj in enriquecidas:
                        o = session.query(Oferta).filter(Oferta.codigo == raw_obj.codigo).first()
                        if o:
                            meta_dict = dict(o.metadata_json or {})
                            raw_meta = raw_obj.metadata or {}
                            for k in ("ticker", "segmento_fii", "patrimonio_mm", "dividend_yield",
                                      "p_vp", "liquidez_diaria_mm", "preco_tela",
                                      "fontes_indicadores_fii", "fonte_indicadores_fii",
                                      "lacuna_motivos"):
                                v = raw_meta.get(k)
                                if v is not None:
                                    meta_dict[k] = v
                            o.metadata_json = meta_dict
                    session.flush()
            except Exception as e:
                logger.warning(f"[Enriquecer] FII indicators falhou: {e}")
                relatorio["erros"].append(f"fii_indicators: {e}")

        # ---------------------------------------------------------------- #
        # Passo 5: Yahoo Finance para FIIs com ticker                        #
        # ---------------------------------------------------------------- #
        logger.info("[Enriquecer] Passo 5: Yahoo Finance FII quotes")
        tickers_yahoo = []
        for o in ofertas:
            meta = o.metadata_json if isinstance(o.metadata_json, dict) else {}
            t = (meta.get("ticker") or "").strip().upper()
            if t and t not in tickers_yahoo and _is_fii_produto(o):
                tickers_yahoo.append(t)
        if tickers_yahoo:
            try:
                from src.collectors.yahoo_finance import (
                    coletar_yahoo_fii,
                    coletar_yahoo_history,
                    coletar_yahoo_dividends,
                )

                yahoo_data = await_async(coletar_yahoo_fii(tickers_yahoo))
                if yahoo_data:
                    for o in ofertas:
                        meta = o.metadata_json if isinstance(o.metadata_json, dict) else {}
                        t = (meta.get("ticker") or "").strip().upper()
                        yq = yahoo_data.get(t)
                        if yq and _is_fii_produto(o):
                            meta = dict(meta)
                            if yq.preco is not None and meta.get("preco_tela") is None:
                                meta["preco_tela"] = yq.preco
                            if yq.dividend_yield is not None and meta.get("dividend_yield") is None:
                                meta["dividend_yield"] = yq.dividend_yield
                            if yq.p_vp is not None and meta.get("p_vp") is None:
                                meta["p_vp"] = yq.p_vp
                            if yq.patrimonio_mm is not None and meta.get("patrimonio_mm") is None:
                                meta["patrimonio_mm"] = yq.patrimonio_mm
                            if yq.volume_medio is not None and meta.get("liquidez_diaria_mm") is None:
                                meta["liquidez_diaria_mm"] = yq.volume_medio
                            if yq.market_cap is not None:
                                meta.setdefault("market_cap", yq.market_cap)
                            if yq.beta is not None:
                                meta.setdefault("beta", yq.beta)
                            if yq.sector:
                                meta.setdefault("setor", yq.sector)
                            if yq.industry:
                                meta.setdefault("industria", yq.industry)
                            fontes = dict(meta.get("fontes_indicadores_fii") or {})
                            if yq.preco is not None:
                                fontes["preco_tela"] = yq.fonte
                            if yq.dividend_yield is not None:
                                fontes["dividend_yield"] = yq.fonte
                            if yq.p_vp is not None:
                                fontes["p_vp"] = yq.fonte
                            if yq.patrimonio_mm is not None:
                                fontes["patrimonio_mm"] = yq.fonte
                            meta["fontes_indicadores_fii"] = fontes
                            o.metadata_json = meta
                            relatorio["yahoo_enriquecidos"] += 1
                    session.flush()

                yahoo_history = await_async(coletar_yahoo_history(tickers_yahoo))
                if yahoo_history:
                    for o in ofertas:
                        meta = o.metadata_json if isinstance(o.metadata_json, dict) else {}
                        t = (meta.get("ticker") or "").strip().upper()
                        hist = yahoo_history.get(t)
                        if hist:
                            meta = dict(meta)
                            meta["yahoo_history"] = hist
                            o.metadata_json = meta
                    session.flush()

                yahoo_dividends = await_async(coletar_yahoo_dividends(tickers_yahoo))
                if yahoo_dividends:
                    for o in ofertas:
                        meta = o.metadata_json if isinstance(o.metadata_json, dict) else {}
                        t = (meta.get("ticker") or "").strip().upper()
                        divs = yahoo_dividends.get(t)
                        if divs:
                            meta = dict(meta)
                            meta["yahoo_dividends"] = divs
                            o.metadata_json = meta
                    session.flush()
            except Exception as e:
                logger.warning(f"[Enriquecer] Yahoo Finance falhou: {e}")
                relatorio["erros"].append(f"yahoo: {e}")

        # ---------------------------------------------------------------- #
        # Passo 6: Sync metadata → Oferta columns                          #
        # ---------------------------------------------------------------- #
        logger.info("[Enriquecer] Passo 6: Sincronizando metadata → colunas")
        _sync_metadata_para_colunas(session, ofertas)
        session.flush()

        # ---------------------------------------------------------------- #
        # Passo 7: Reconciliation (aplicar valores extraidos)               #
        # ---------------------------------------------------------------- #
        logger.info("[Enriquecer] Passo 7: Reconciliacao de extracoes")
        try:
            from src.agents.reconciliacao import reconciliar_extracoes
            reconciliadas = reconciliar_extracoes(session)
            relatorio["reconciliados"] = reconciliadas
            logger.info(f"[Enriquecer] {reconciliadas} extracoes reconciliadas")
        except Exception as e:
            logger.warning(f"[Enriquecer] Reconciliacao falhou: {e}")
            relatorio["erros"].append(f"reconciliacao: {e}")

        session.flush()

        # ---------------------------------------------------------------- #
        # Passo 8: Gerar complementos                                       #
        # ---------------------------------------------------------------- #
        logger.info("[Enriquecer] Passo 8: Gerando complementos")
        try:
            from src.analytics.complementos import gerar_complementos_universais

            macro_row = session.query(MacroDiaria).order_by(MacroDiaria.data.desc()).first()
            macro_dict = {
                "selic_atual": macro_row.selic_atual,
                "selic_proxima": macro_row.selic_proxima,
                "ipca_12m": macro_row.ipca_12m,
                "ipca_proximo_12m": macro_row.ipca_proximo_12m,
                "igpm_12m": macro_row.igpm_12m,
                "regime_mercado": macro_row.regime_mercado,
                "curva_di": macro_row.curva_di,
            } if macro_row else {}

            todas = session.query(Oferta).all()
            atualizadas = gerar_complementos_universais(todas, macro_dict)
            relatorio["complementos_gerados"] = atualizadas
            logger.info(f"[Enriquecer] Complementos: {atualizadas} atualizadas")
        except Exception as e:
            logger.warning(f"[Enriquecer] Complementos falhou: {e}")
            relatorio["erros"].append(f"complementos: {e}")

        # ---------------------------------------------------------------- #
        # Passo 9: DFP - Indicadores fundamentais dos emissores              #
        # ---------------------------------------------------------------- #
        logger.info("[Enriquecer] Passo 9: DFP - indicadores fundamentais")
        try:
            from src.collectors.cvm_dfp import coletar_dfp_emissores

            cnpjs_emissores = list({
                re.sub(r"\D+", "", str(o.cnpj_emissor or ""))
                for o in ofertas if o.cnpj_emissor
            })
            if cnpjs_emissores:
                dfp_result = asyncio.run(coletar_dfp_emissores(cnpjs=cnpjs_emissores))
                for o in ofertas:
                    cnpj = re.sub(r"\D+", "", str(o.cnpj_emissor or ""))
                    ind = dfp_result.get(cnpj)
                    if ind:
                        meta = dict(o.metadata_json or {})
                        meta.setdefault("dfp_ano", ind.ano)
                        meta.setdefault("dfp_ativo_total", ind.ativo_total)
                        meta.setdefault("dfp_patrimonio_liquido", ind.patrimonio_liquido)
                        meta.setdefault("dfp_receita_liquida", ind.receita_liquida)
                        meta.setdefault("dfp_lucro_liquido", ind.lucro_liquido)
                        meta.setdefault("dfp_roe", ind.roe)
                        meta.setdefault("dfp_divida_ebitda", ind.divida_ebitda)
                        meta.setdefault("dfp_cobertura_juros", ind.cobertura_juros)
                        meta.setdefault("dfp_liquidez_corrente", ind.liquidez_corrente)
                        o.metadata_json = meta
                session.flush()
                relatorio["dfp_enriquecidos"] = len(dfp_result)
                logger.info(f"[Enriquecer] DFP: {len(dfp_result)} emissores enriquecidos")
            else:
                logger.info("[Enriquecer] DFP: nenhum CNPJ para consultar")
        except Exception as e:
            logger.warning(f"[Enriquecer] DFP falhou: {e}")
            relatorio["erros"].append(f"dfp: {e}")

        session.commit()
        _fill_report(ofertas, relatorio)
        logger.info(f"[Enriquecer] Concluido: {relatorio}")
        return relatorio

    except Exception as e:
        session.rollback()
        logger.error(f"[Enriquecer] Erro fatal: {e}")
        return {"status": "erro", "mensagem": str(e), "total": 0}
    finally:
        session.close()


_MAP_METADATA_PARA_COLUNA = {
    "volume_mm": "volume_mm",
    "preco_oferta": "preco_oferta",
    "coordenador": "coordenador",
    "ticker": "ticker",
    "segmento_fii": "segmento_fii",
    "gestor": "gestor",
    "administrador": "administrador",
    "patrimonio_mm": "patrimonio_mm",
    "dividend_yield": "dividend_yield",
    "p_vp": "p_vp",
    "liquidez_diaria_mm": "liquidez_diaria_mm",
    "preco_tela": "preco_tela",
    "desconto_premio_tela_pct": "desconto_premio_tela_pct",
    "cnpj": "cnpj",
    "cnpj_emissor": "cnpj_emissor",
    "cnpj_fundo": "cnpj_fundo",
    "razao_social_cnpj": "razao_social_cnpj",
    "nome_fantasia": "nome_fantasia",
    "data_emissao": "data_emissao",
    "data_registro": "data_registro",
    "tipo_oferta": "tipo_oferta",
    "garantias": "garantias",
    "quantidade_total": "quantidade_total",
    "municipio": "municipio",
    "uf": "uf",
    "natureza_juridica": "natureza_juridica",
    "cnae_fiscal_descricao": "cnae_fiscal_descricao",
    "situacao_cadastral": "situacao_cadastral",
    "data_inicio_atividade": "data_inicio_atividade",
    "endereco": "endereco",
    "publico_alvo": "publico_alvo",
    "status_ciclo": "status_ciclo",
    "regime_distribuicao": "regime_distribuicao",
    "mercado_negociacao": "mercado_negociacao",
    "prazo_reserva_dias": "prazo_reserva_dias",
    "destinacao_recursos": "destinacao_recursos",
    "id_requerimento": "id_requerimento",
    "porte": "porte",
    "capital_social": "capital_social",
    "data_situacao_cadastral": "data_situacao_cadastral",
    "cep": "cep",
    "especie": "especie",
    "forma": "forma",
    "prazo_dias": "prazo_dias",
}


def _sync_metadata_para_colunas(session, ofertas: list[Oferta]) -> int:
    atualizadas = 0
    for o in ofertas:
        meta = o.metadata_json if isinstance(o.metadata_json, dict) else {}
        if not meta:
            continue
        alterado = False
        for chave_meta, chave_coluna in _MAP_METADATA_PARA_COLUNA.items():
            valor = meta.get(chave_meta)
            if valor is not None and getattr(o, chave_coluna, None) is None:
                try:
                    if isinstance(valor, (int, float)):
                        setattr(o, chave_coluna, float(valor))
                    elif isinstance(valor, str):
                        setattr(o, chave_coluna, valor)
                    else:
                        setattr(o, chave_coluna, str(valor))
                    alterado = True
                except Exception:
                    pass
        if alterado:
            atualizadas += 1
    return atualizadas


def _tem_cnpj_preenchido(o: Oferta) -> bool:
    meta = o.metadata_json if isinstance(o.metadata_json, dict) else {}
    return bool(meta.get("cnpj") or meta.get("cnpj_emissor") or meta.get("cnpj_fundo")
                or meta.get("razao_social_cnpj") or meta.get("nome_fantasia"))


def _is_fii_produto(o: Oferta) -> bool:
    p = (o.produto or "").lower()
    return p in ("fii", "cotas_de_fii", "fiagro", "cotas_de_fiagro",
                  "fundo imobiliario", "fundo de investimento imobiliario")


def _oferta_para_raw(o: Oferta):
    from src.models.raw import RawOffer
    meta = o.metadata_json if isinstance(o.metadata_json, dict) else {}
    extras = {}
    if hasattr(o, "isin") and o.isin:
        extras["isin"] = o.isin
    if hasattr(o, "ticker") and o.ticker:
        extras["ticker"] = o.ticker
    # merge extras into metadata so they survive the round-trip
    merged = dict(meta)
    merged.update(extras)
    return RawOffer(
        codigo=o.codigo or o.id,
        emissor=o.emissor,
        produto=o.produto,
        fonte=o.fonte,
        indexador=o.indexador,
        taxa_raw=o.taxa_raw,
        vencimento=o.vencimento,
        rating=o.rating,
        coordenador=o.coordenador,
        volume_mm=o.volume_mm,
        metadata=merged,
    )


def await_async(coro):
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            import threading
            result = []
            exception = []

            def runner():
                try:
                    import nest_asyncio
                    nest_asyncio.apply()
                    result.append(asyncio.run(coro))
                except ImportError:
                    result.append(asyncio.run(coro))
                except Exception as e:
                    exception.append(e)

            t = threading.Thread(target=runner, daemon=True)
            t.start()
            t.join()
            if exception:
                raise exception[0]
            return result[0] if result else None
        return loop.run_until_complete(coro)
    except RuntimeError:
        return asyncio.run(coro)


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    force = "--force" in sys.argv
    incluir_jina = "--incluir-jina" in sys.argv
    print("\n=== Enriquecimento em massa de ofertas ===\n")
    r = enriquecer_todas_ofertas(force=force, incluir_jina=incluir_jina)
    print(f"\nRelatorio: {r}")
