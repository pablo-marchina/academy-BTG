from __future__ import annotations

from datetime import date, datetime
from typing import Any

from ..collectors.source_catalog import source_rank

STATUS_DERIVADO = "derivado"


def derivar_oferta_dict(oferta: dict[str, Any], macro: dict[str, Any] | None = None) -> dict[str, Any]:
    """Calcula campos derivados auditaveis para uma oferta em dict."""
    oferta = dict(oferta)
    meta = dict(oferta.get("metadata") or {})
    _aplicar_derivacoes(oferta, meta, macro or {})
    oferta["metadata"] = meta
    return oferta


def derivar_oferta_db(oferta, macro: dict[str, Any] | None = None) -> bool:
    """Calcula e materializa derivados em uma instancia SQLAlchemy de Oferta."""
    meta = dict(oferta.metadata_json or {})
    dados = _oferta_para_dict(oferta, meta)
    antes = _snapshot_derivados(meta)
    _aplicar_derivacoes(dados, meta, macro or {})

    for campo in meta.get("derivados", {}):
        if hasattr(oferta, campo) and _pode_materializar_derivado(getattr(oferta, campo, None)):
            setattr(oferta, campo, dados.get(campo) if dados.get(campo) not in (None, "") else _valor_derivado(meta, campo))
    oferta.metadata_json = meta
    return antes != _snapshot_derivados(meta)


def derivar_ofertas_db(ofertas: list[Any], macro: dict[str, Any] | None = None) -> int:
    atualizadas = 0
    for oferta in ofertas:
        if derivar_oferta_db(oferta, macro):
            atualizadas += 1
    return atualizadas


def metricas_derivados(metadata: dict[str, Any] | None) -> dict[str, Any]:
    meta = metadata if isinstance(metadata, dict) else {}
    derivados = meta.get("derivados") if isinstance(meta.get("derivados"), dict) else {}
    campo_fontes = meta.get("campo_fontes") if isinstance(meta.get("campo_fontes"), dict) else {}
    total_fontes = len(campo_fontes)
    observados = sum(1 for info in campo_fontes.values() if isinstance(info, dict) and info.get("status") == "observado")
    conectados = sum(1 for info in campo_fontes.values() if isinstance(info, dict) and str(info.get("status", "")).startswith("conectado"))
    source_ranks = [
        float(info.get("source_rank"))
        for info in campo_fontes.values()
        if isinstance(info, dict) and info.get("source_rank") is not None
    ]
    return {
        "campos_derivados": len(derivados),
        "percentual_campos_derivados": round(len(derivados) / total_fontes, 4) if total_fontes else 0.0,
        "percentual_campos_observados": round(observados / total_fontes, 4) if total_fontes else 0.0,
        "percentual_campos_conectados": round(conectados / total_fontes, 4) if total_fontes else 0.0,
        "source_rank_medio": round(sum(source_ranks) / len(source_ranks), 2) if source_ranks else None,
        "score_confianca_dados": _score_confianca_dados(meta),
    }


def _aplicar_derivacoes(dados: dict[str, Any], meta: dict[str, Any], macro: dict[str, Any]) -> None:
    meta.setdefault("derivados", {})
    meta.setdefault("campo_fontes", {})
    meta.setdefault("conflitos", [])

    _derivar_valor_patrimonial_por_cota(dados, meta)
    _derivar_pvp(dados, meta)
    _derivar_desconto_premio(dados, meta)
    _derivar_escalas(dados, meta)
    _derivar_quantidade_total(dados, meta)
    _derivar_preco_oferta(dados, meta)
    _derivar_prazos(dados, meta)
    _derivar_renda_fixa(dados, meta, macro)
    _derivar_qualidade(dados, meta)


def _derivar_valor_patrimonial_por_cota(dados: dict[str, Any], meta: dict[str, Any]) -> None:
    vpc_observado = _num(_get(dados, meta, "valor_patrimonial_por_cota", "valor_patrimonial"))
    if vpc_observado:
        _registrar_derivado(
            dados,
            meta,
            "valor_patrimonial_por_cota",
            vpc_observado,
            "valor_patrimonial_por_cota observado em fonte publica",
            {"valor_patrimonial_por_cota": vpc_observado},
            "Valor patrimonial por cota normalizado a partir de campo publico equivalente.",
        )
        return

    patrimonio = _num(_get(dados, meta, "patrimonio_liquido", "patrimonio"))
    if patrimonio is None:
        patrimonio_mm = _num(_get(dados, meta, "patrimonio_mm"))
        patrimonio = patrimonio_mm * 1_000_000 if patrimonio_mm else None
    cotas = _num(_get(dados, meta, "numero_cotas", "quantidade_cotas", "cotas_emitidas", "quantidade_total"))
    if patrimonio and cotas:
        _registrar_derivado(
            dados,
            meta,
            "valor_patrimonial_por_cota",
            patrimonio / cotas,
            "patrimonio_liquido / numero_cotas",
            {"patrimonio_liquido": patrimonio, "numero_cotas": cotas},
            "Calculado a partir de patrimonio liquido e numero de cotas observados.",
        )


def _derivar_pvp(dados: dict[str, Any], meta: dict[str, Any]) -> None:
    preco = _num(_get(dados, meta, "preco_tela", "preco_mercado"))
    vpc = _num(_get(dados, meta, "valor_patrimonial_por_cota"))
    if preco and vpc:
        _registrar_derivado(
            dados,
            meta,
            "p_vp",
            preco / vpc,
            "preco_tela / valor_patrimonial_por_cota",
            {"preco_tela": preco, "valor_patrimonial_por_cota": vpc},
            "P/VP calculado com preco de tela e valor patrimonial por cota.",
        )


def _derivar_desconto_premio(dados: dict[str, Any], meta: dict[str, Any]) -> None:
    preco_tela = _num(_get(dados, meta, "preco_tela", "preco_mercado"))
    preco_oferta = _num(_get(dados, meta, "preco_oferta", "valor_nominal"))
    if preco_tela and preco_oferta:
        _registrar_derivado(
            dados,
            meta,
            "desconto_premio_tela_pct",
            (preco_tela - preco_oferta) / preco_tela * 100,
            "(preco_tela - preco_oferta) / preco_tela * 100",
            {"preco_tela": preco_tela, "preco_oferta": preco_oferta},
            "Desconto ou premio calculado contra preco de tela observado.",
        )


def _derivar_escalas(dados: dict[str, Any], meta: dict[str, Any]) -> None:
    valor_total = _num(_get(dados, meta, "valor_total", "volume_total"))
    if valor_total:
        _registrar_derivado(
            dados,
            meta,
            "volume_mm",
            valor_total / 1_000_000,
            "valor_total / 1_000_000",
            {"valor_total": valor_total},
            "Volume em milhoes calculado a partir do valor total observado.",
        )
    patrimonio_liquido = _num(_get(dados, meta, "patrimonio_liquido"))
    if patrimonio_liquido:
        _registrar_derivado(
            dados,
            meta,
            "patrimonio_mm",
            patrimonio_liquido / 1_000_000,
            "patrimonio_liquido / 1_000_000",
            {"patrimonio_liquido": patrimonio_liquido},
            "Patrimonio em milhoes calculado a partir do patrimonio liquido observado.",
        )
    volume_diario = _num(_get(dados, meta, "volume_medio_diario"))
    if volume_diario:
        _registrar_derivado(
            dados,
            meta,
            "liquidez_diaria_mm",
            volume_diario / 1_000_000,
            "volume_medio_diario / 1_000_000",
            {"volume_medio_diario": volume_diario},
            "Liquidez diaria em milhoes calculada a partir do volume medio diario.",
        )


def _derivar_quantidade_total(dados: dict[str, Any], meta: dict[str, Any]) -> None:
    series = _get(dados, meta, "series", "lotes", "grupos")
    if not isinstance(series, list):
        return
    total = 0.0
    for serie in series:
        if not isinstance(serie, dict):
            continue
        qtd = _num(serie.get("quantidadeAtivos") or serie.get("quantidade_ativos") or serie.get("quantidade"))
        total += qtd or 0
    if total > 0:
        _registrar_derivado(
            dados,
            meta,
            "quantidade_total",
            total,
            "soma(quantidadeAtivos das series)",
            {"series": "quantidades observadas em series/lotes"},
            "Quantidade total calculada pela soma das series/lotes observados.",
        )


def _derivar_preco_oferta(dados: dict[str, Any], meta: dict[str, Any]) -> None:
    valor_nominal = _num(_get(dados, meta, "valor_nominal", "valor_nominal_unitario"))
    if valor_nominal:
        _registrar_derivado(
            dados,
            meta,
            "preco_oferta",
            valor_nominal,
            "valor_nominal",
            {"valor_nominal": valor_nominal},
            "Preco de oferta derivado do valor nominal unitario observado.",
        )


def _derivar_prazos(dados: dict[str, Any], meta: dict[str, Any]) -> None:
    inicio = _data(_get(dados, meta, "inicio_reserva"))
    fim = _data(_get(dados, meta, "fim_reserva"))
    if inicio and fim:
        _registrar_derivado(
            dados,
            meta,
            "prazo_reserva_dias",
            max((fim - inicio).days, 0),
            "fim_reserva - inicio_reserva",
            {"inicio_reserva": inicio.isoformat(), "fim_reserva": fim.isoformat()},
            "Prazo de reserva calculado a partir das datas observadas.",
        )
    vencimento = _data(_get(dados, meta, "vencimento"))
    data_base = _data(_get(dados, meta, "data_base", "data_coleta")) or date.today()
    if vencimento:
        meses = max((vencimento.year - data_base.year) * 12 + (vencimento.month - data_base.month), 0)
        _registrar_derivado(
            dados,
            meta,
            "prazo_meses",
            meses,
            "vencimento - data_base em meses",
            {"vencimento": vencimento.isoformat(), "data_base": data_base.isoformat()},
            "Prazo em meses calculado a partir do vencimento observado.",
        )
        _registrar_derivado(
            dados,
            meta,
            "prazo_anos",
            meses / 12,
            "prazo_meses / 12",
            {"prazo_meses": meses},
            "Prazo em anos calculado a partir do prazo em meses.",
        )


def _derivar_renda_fixa(dados: dict[str, Any], meta: dict[str, Any], macro: dict[str, Any]) -> None:
    taxa = _num(_get(dados, meta, "taxa_cdi", "taxa_ipca", "taxa_pre"))
    prazo_dias = int(_num(_get(dados, meta, "prazo_dias")) or 365)
    produto = str(_get(dados, meta, "produto") or "").lower()
    if taxa:
        aliquota = _aliquota_ir(prazo_dias, produto)
        taxa_liquida = taxa if aliquota == 0 else taxa * (1 - aliquota / 100)
        _registrar_derivado(
            dados,
            meta,
            "taxa_liquida",
            taxa_liquida,
            "taxa_observada * (1 - aliquota_ir)",
            {"taxa_observada": taxa, "aliquota_ir": aliquota, "prazo_dias": prazo_dias},
            "Taxa liquida calculada pela tabela regressiva de IR quando aplicavel.",
        )
        if aliquota == 0:
            gross = taxa / (1 - 0.15)
            _registrar_derivado(
                dados,
                meta,
                "taxa_bruta_equivalente",
                gross,
                "taxa_isenta / (1 - 15%)",
                {"taxa_isenta": taxa},
                "Taxa bruta equivalente para comparacao de produtos isentos.",
            )
    taxa_observada = taxa or _num(_get(dados, meta, "taxa_raw"))
    curva = _num(_get(dados, meta, "taxa_curva")) or _curva_referencia(meta, macro)
    if taxa_observada is not None and curva is not None:
        _registrar_derivado(
            dados,
            meta,
            "spread_curva_bps",
            (taxa_observada - curva) * 100,
            "(taxa_observada - curva_referencia) * 100",
            {"taxa_observada": taxa_observada, "curva_referencia": curva},
            "Spread calculado contra curva de referencia observada.",
        )


def _derivar_qualidade(dados: dict[str, Any], meta: dict[str, Any]) -> None:
    metricas = metricas_derivados(meta)
    for campo, valor in metricas.items():
        if valor is None:
            continue
        _registrar_derivado(
            dados,
            meta,
            campo,
            valor,
            "metricas(campo_fontes, derivados)",
            {"campo_fontes": len(meta.get("campo_fontes", {})), "derivados": len(meta.get("derivados", {}))},
            "Metrica de qualidade calculada a partir da auditoria dos campos.",
            materializar=False,
        )
    meta["metricas_derivados"] = metricas


def _registrar_derivado(
    dados: dict[str, Any],
    meta: dict[str, Any],
    campo: str,
    valor: Any,
    formula: str,
    insumos: dict[str, Any],
    motivo: str,
    materializar: bool = True,
) -> None:
    valor = _round(valor)
    atual = dados.get(campo)
    fonte_existente = _fonte_existente(meta, campo)
    if _preenchido(atual) and not _valor_generico(atual) and fonte_existente:
        derivado_existente = meta.get("derivados", {}).get(campo)
        if derivado_existente and derivado_existente.get("valor") == valor:
            return
        if _num(atual) is not None and _num(valor) is not None and abs(float(_num(atual)) - float(_num(valor))) > 0.01:
            meta.setdefault("conflitos", []).append(
                {
                    "campo": campo,
                    "observado": atual,
                    "derivado": valor,
                    "formula": formula,
                    "status": "observado_preservado",
                }
            )
        return
    if _preenchido(atual) and not _valor_generico(atual) and _num(atual) is not None and _num(valor) is not None:
        if abs(float(_num(atual)) - float(_num(valor))) > 0.01:
            meta.setdefault("conflitos", []).append(
                {
                    "campo": campo,
                    "observado": atual,
                    "derivado": valor,
                    "formula": formula,
                    "status": "valor_materializado_preservado",
                }
            )
            return

    fontes_insumos = {k: _fonte_insumo(meta, k) for k in insumos}
    registro = {
        "valor": valor,
        "formula": formula,
        "insumos": insumos,
        "fontes_insumos": fontes_insumos,
        "status": STATUS_DERIVADO,
        "observed": False,
        "derivation_confidence": _confianca_derivacao(fontes_insumos),
        "motivo": motivo,
    }
    meta.setdefault("derivados", {})[campo] = registro
    meta.setdefault("campo_fontes", {})[campo] = {
        "fonte": "calculo_derivado",
        "status": STATUS_DERIVADO,
        "formula": formula,
        "insumos": insumos,
        "fontes_insumos": fontes_insumos,
        "observed": False,
        "match_method": "calculo_auditavel",
        "match_confidence": registro["derivation_confidence"],
        "source_rank": 900,
    }
    if materializar:
        dados[campo] = valor


def _get(dados: dict[str, Any], meta: dict[str, Any], *keys: str) -> Any:
    for key in keys:
        value = dados.get(key)
        if _preenchido(value):
            return value
        value = meta.get(key)
        if _preenchido(value):
            return value
        derivado = meta.get("derivados", {}).get(key)
        if isinstance(derivado, dict) and _preenchido(derivado.get("valor")):
            return derivado.get("valor")
    return None


def _num(value: Any) -> float | None:
    if value in (None, "", [], {}):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    texto = str(value).strip().replace("R$", "").replace("%", "")
    if "," in texto:
        texto = texto.replace(".", "").replace(",", ".")
    try:
        return float(texto)
    except ValueError:
        return None


def _data(value: Any) -> date | None:
    if value in (None, ""):
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    texto = str(value)[:10]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(texto, fmt).date()
        except ValueError:
            pass
    return None


def _aliquota_ir(prazo_dias: int, produto: str) -> float:
    if produto in {"lci", "lca", "cri", "cra"}:
        return 0.0
    if prazo_dias <= 180:
        return 22.5
    if prazo_dias <= 360:
        return 20.0
    if prazo_dias <= 720:
        return 17.5
    return 15.0


def _curva_referencia(meta: dict[str, Any], macro: dict[str, Any]) -> float | None:
    curva = meta.get("curva_referencia") or macro.get("curva_referencia")
    valor = _num(curva)
    if valor is not None:
        return valor
    return _num(macro.get("di_overnight") or macro.get("selic_atual"))


def _fonte_insumo(meta: dict[str, Any], campo: str) -> dict[str, Any]:
    info = (meta.get("campo_fontes") or {}).get(campo)
    if isinstance(info, dict):
        return info
    return {"fonte": "oferta_materializada", "source_rank": source_rank("cvm_sre")}


def _confianca_derivacao(fontes_insumos: dict[str, Any]) -> float:
    if not fontes_insumos:
        return 0.6
    ranks = []
    for info in fontes_insumos.values():
        rank = info.get("source_rank") if isinstance(info, dict) else None
        if rank is None and isinstance(info, dict):
            rank = source_rank(info.get("fonte"))
        ranks.append(float(rank or 900))
    media = sum(ranks) / len(ranks)
    return round(max(0.45, min(0.95, 1 - (media / 1200))), 3)


def _score_confianca_dados(meta: dict[str, Any]) -> float:
    campo_fontes = meta.get("campo_fontes") if isinstance(meta.get("campo_fontes"), dict) else {}
    if not campo_fontes:
        return 0.0
    pontos = 0.0
    for info in campo_fontes.values():
        if not isinstance(info, dict):
            continue
        status = info.get("status")
        if status == "observado":
            pontos += 1.0
        elif status == "derivado":
            pontos += 0.82
        elif str(status or "").startswith("conectado"):
            pontos += 0.65
        else:
            pontos += 0.25
    return round(pontos / len(campo_fontes), 4)


def _oferta_para_dict(oferta, meta: dict[str, Any]) -> dict[str, Any]:
    dados = {"metadata": meta}
    for campo in [
        "produto",
        "codigo",
        "emissor",
        "indexador",
        "taxa_raw",
        "vencimento",
        "volume_mm",
        "taxa_cdi",
        "taxa_ipca",
        "taxa_pre",
        "spread_curva_bps",
        "taxa_liquida",
        "ticker",
        "patrimonio_mm",
        "dividend_yield",
        "p_vp",
        "preco_oferta",
        "preco_tela",
        "liquidez_diaria_mm",
        "desconto_premio_tela_pct",
        "prazo_reserva_dias",
    ]:
        if hasattr(oferta, campo):
            dados[campo] = getattr(oferta, campo)
    return dados


def _valor_derivado(meta: dict[str, Any], campo: str) -> Any:
    info = meta.get("derivados", {}).get(campo)
    return info.get("valor") if isinstance(info, dict) else None


def _snapshot_derivados(meta: dict[str, Any]) -> str:
    return str(sorted((meta.get("derivados") or {}).items()))


def _pode_materializar_derivado(valor: Any) -> bool:
    return not _preenchido(valor) or _valor_generico(valor)


def _preenchido(valor: Any) -> bool:
    if valor is None:
        return False
    if isinstance(valor, str):
        return valor.strip() != ""
    if isinstance(valor, (list, tuple, set, dict)):
        return len(valor) > 0
    return True


def _valor_generico(valor: Any) -> bool:
    return str(valor or "").strip().lower() in {"nao observado", "n/d", "-", "indisponivel"}


def _fonte_existente(meta: dict[str, Any], campo: str) -> bool:
    info = (meta.get("campo_fontes") or {}).get(campo)
    if not isinstance(info, dict):
        return False
    fonte = str(info.get("fonte") or "")
    return bool(fonte and fonte != "calculo_derivado")


def _round(valor: Any) -> Any:
    if isinstance(valor, float):
        return round(valor, 4)
    return valor
