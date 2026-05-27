from __future__ import annotations

from collections import Counter
from datetime import date, datetime
from statistics import mean
from typing import Any

from ..db.models import Oferta

CRITICOS = {"taxa_raw", "ticker", "rating", "vencimento", "volume_mm", "isin"}
FII_PRODUTOS = {"fii", "cotas_de_fii", "fiagro", "cotas_de_fiagro", "fundo imobiliario"}

AREAS_BASE = [
    "identificacao",
    "produto",
    "condicoes_oferta",
    "risco",
    "cronograma",
    "participantes",
    "documentos",
    "mercado",
    "contexto_comercial",
    "lacunas_e_confianca",
]

PERFIS_PRODUTO = {
    "debenture": "Titulo de divida corporativa usado para captacao de empresas.",
    "debentures": "Titulo de divida corporativa usado para captacao de empresas.",
    "cri": "Credito privado com lastro imobiliario.",
    "cra": "Credito privado com lastro do agronegocio.",
    "fii": "Fundo imobiliario ou oferta de cotas imobiliarias.",
    "cotas_de_fii": "Oferta de cotas de fundo imobiliario.",
    "fiagro": "Fundo ligado ao agronegocio.",
    "cotas_de_fiagro": "Oferta de cotas de fundo ligado ao agronegocio.",
    "fidc": "Fundo de direitos creditorios.",
    "cdb": "Deposito bancario emitido por instituicao financeira.",
    "lci": "Credito imobiliario bancario, normalmente isento para pessoa fisica.",
    "lca": "Credito do agronegocio bancario, normalmente isento para pessoa fisica.",
}

AREA_FIELDS = {
    "identificacao": ["codigo", "emissor", "cnpj", "razao_social_cnpj", "nome_fantasia", "isin", "ticker"],
    "produto": [
        "produto",
        "perfil_produto",
        "fonte_original",
        "status_ciclo",
        "publico_alvo",
        "natureza_juridica",
        "cnae_fiscal_descricao",
    ],
    "condicoes_oferta": [
        "indexador",
        "taxa_raw",
        "taxa_cdi",
        "taxa_ipca",
        "taxa_pre",
        "percentual_cdi",
        "taxa_liquida",
        "taxa_bruta_equivalente",
        "vencimento",
        "prazo_meses",
        "prazo_anos",
        "volume_mm",
        "valor_total",
        "valor_nominal",
        "quantidade_total",
        "preco_oferta",
        "valor_patrimonial_por_cota",
        "regime_distribuicao",
        "mercado_negociacao",
    ],
    "risco": ["rating", "rating_agencia", "score_atratividade", "score_confianca", "garantia", "lastro", "subordinacao"],
    "cronograma": ["status_ciclo", "data_coleta", "inicio_reserva", "fim_reserva", "liquidacao", "prazo_reserva_dias"],
    "participantes": ["coordenador", "gestor", "administrador", "custodiante", "escriturador"],
    "documentos": ["url_origem", "id_requerimento", "documentos_vinculados", "documentos_analisados", "fontes_expandidas"],
    "mercado": ["benchmark_contextual", "pares_comparaveis", "spread_curva_bps", "cluster_peers", "municipio", "uf"],
    "contexto_comercial": ["prioridade_comercial", "tese_comercial", "proximas_acoes"],
    "lacunas_e_confianca": [
        "lacunas",
        "match_confidence",
        "status_geral",
        "campos_por_status",
        "percentual_campos_derivados",
        "percentual_campos_observados",
        "percentual_campos_conectados",
        "source_rank_medio",
        "score_confianca_dados",
    ],
    "fii_indicadores": [
        "ticker",
        "segmento_fii",
        "gestor",
        "administrador",
        "patrimonio_mm",
        "valor_patrimonial_por_cota",
        "numero_cotas",
        "dividend_yield",
        "p_vp",
        "preco_tela",
        "liquidez_diaria_mm",
        "desconto_premio_tela_pct",
    ],
}

ATRIBUTOS_OFERTA = {
    "codigo",
    "fonte",
    "produto",
    "emissor",
    "indexador",
    "taxa_raw",
    "vencimento",
    "rating",
    "coordenador",
    "volume_mm",
    "isin",
    "publico_alvo",
    "status_ciclo",
    "url_origem",
    "taxa_cdi",
    "taxa_ipca",
    "taxa_pre",
    "spread_curva_bps",
    "taxa_liquida",
    "score_atratividade",
    "score_confianca",
    "cluster_peers",
    "ticker",
    "segmento_fii",
    "gestor",
    "administrador",
    "patrimonio_mm",
    "dividend_yield",
    "p_vp",
    "preco_oferta",
    "preco_tela",
    "liquidez_diaria_mm",
    "desconto_premio_tela_pct",
    "data_coleta",
    "prazo_reserva_dias",
}


def gerar_complementos_universais(ofertas: list[Oferta], macro: dict[str, Any] | None = None) -> int:
    macro = macro or {}
    pares = _pares_por_produto(ofertas)
    atualizadas = 0
    for oferta in ofertas:
        meta = dict(oferta.metadata_json or {})
        produto = _produto(oferta)
        complemento = _complemento_oferta(oferta, pares.get(produto, []), macro)
        if meta.get("complementos") != complemento:
            meta["complementos"] = complemento
            meta["tem_complemento"] = True
            meta["percentual_areas_completas"] = complemento["metricas"]["percentual_areas_completas"]
            meta["areas_vazias"] = complemento["metricas"]["areas_vazias"]
            oferta.metadata_json = meta
            atualizadas += 1
    return atualizadas


def resumo_complementos(ofertas: list[Oferta]) -> dict[str, Any]:
    total = len(ofertas)
    com = [o for o in ofertas if isinstance(o.metadata_json, dict) and o.metadata_json.get("tem_complemento")]
    status = Counter()
    areas_total = 0
    areas_completas = 0
    areas_vazias = 0
    for oferta in com:
        comp = oferta.metadata_json.get("complementos") or {}
        metricas = comp.get("metricas") or {}
        areas_total += int(metricas.get("total_areas") or 0)
        areas_completas += int(metricas.get("areas_completas") or 0)
        areas_vazias += int(metricas.get("areas_vazias") or 0)
        for area in (comp.get("areas") or {}).values():
            for campo in (area.get("campos") or {}).values():
                status[str(campo.get("status") or "desconhecido")] += 1
    return {
        "ofertas_com_complemento": len(com),
        "percentual_ofertas_com_complemento": round(len(com) / total, 4) if total else 0,
        "areas_completas": areas_completas,
        "areas_vazias": areas_vazias,
        "percentual_areas_completas": round(areas_completas / areas_total, 4) if areas_total else 0,
        "campos_por_status": dict(sorted(status.items())),
    }


def _complemento_oferta(oferta: Oferta, pares: list[Oferta], macro: dict[str, Any]) -> dict[str, Any]:
    produto = _produto(oferta)
    areas = {}
    for area_nome in _areas_esperadas(produto):
        campos = {campo: _resolver_campo(oferta, campo, pares, macro) for campo in AREA_FIELDS[area_nome]}
        observados = sum(1 for c in campos.values() if c["observed"])
        todos_indisponiveis = all(
            c["status"] in ("indisponivel", "nao_aplicavel") for c in campos.values()
        )
        areas[area_nome] = {
            "status": "vazia" if todos_indisponiveis else "preenchida",
            "campos": campos,
            "completude": observados / len(campos) if campos else 0.0,
            "observados": observados,
            "nao_observados": sum(1 for c in campos.values() if not c["observed"]),
        }

    metricas = _metricas_areas(areas)
    return {
        "schema_version": "3.0",
        "status": "areas_completas" if metricas["areas_vazias"] == 0 else "areas_incompletas",
        "match_method": "observado_expansao_flexivel_contextual",
        "match_confidence": metricas["match_confidence"],
        "areas": areas,
        "campos": _compat_campos(areas),
        "metricas": metricas,
        "fontes_expandidas_sugeridas": _fontes_para_lacunas(oferta),
    }


def _resolver_campo(oferta: Oferta, campo: str, pares: list[Oferta], macro: dict[str, Any]) -> dict[str, Any]:
    derivado = _derivado_campo(oferta, campo)
    if derivado is not None:
        return derivado

    observado = _valor_observado(oferta, campo)
    if _preenchido(observado):
        return _campo(
            observado,
            "observado",
            _fonte_campo(oferta, campo),
            1.0,
            True,
            "campo observado em oferta materializada, documento ou fonte integrada",
            "observado_materializado",
        )

    conectado = _conectar_flexivel(oferta, campo, pares)
    if conectado is not None:
        status = "conectado_flexivel_alta" if campo not in CRITICOS else "conectado_flexivel_alta"
        return _campo(
            conectado,
            status,
            "pares_publicos_compativeis",
            0.72 if campo not in CRITICOS else 0.8,
            False,
            "valor conectado por pares com produto, emissor ou fonte compativel",
            "nome_produto_fonte_compativel",
        )

    contextual = _inferir_contextual(oferta, campo, pares, macro)
    if contextual is not None:
        return _campo(
            contextual,
            "inferido_contextual",
            "perfil_macro_pares_fontes_publicas",
            0.35,
            False,
            "informacao contextual para nao deixar a area vazia; nao e dado observado",
            "inferido_contextual",
        )

    if _nao_aplicavel(oferta, campo):
        return _campo(
            "Nao aplicavel ao produto",
            "nao_aplicavel",
            "regra_de_produto",
            1.0,
            False,
            "campo nao se aplica a este tipo de oferta",
            "regra_produto",
        )

    return _campo(
        "Nao observado nas fontes publicas atuais",
        "indisponivel",
        "busca_publica_sem_evidencia_suficiente",
        0.0,
        False,
        _motivo_indisponivel(oferta, campo),
        "lacuna_apos_expansao",
    )


def _campo(
    valor: Any,
    status: str,
    fonte: str,
    confianca: float,
    observed: bool,
    motivo: str,
    match_method: str,
) -> dict[str, Any]:
    return {
        "valor": _serializar(valor),
        "status": status,
        "fonte": fonte,
        "evidencia": motivo if not observed else f"{fonte}: {valor}",
        "match_method": match_method,
        "match_confidence": confianca,
        "observed": observed,
        "motivo": motivo,
    }


def _derivado_campo(oferta: Oferta, campo: str) -> dict[str, Any] | None:
    meta = oferta.metadata_json if isinstance(oferta.metadata_json, dict) else {}
    derivados = meta.get("derivados") or {}
    info = derivados.get(campo) if isinstance(derivados, dict) else None
    if not isinstance(info, dict) or not _preenchido(info.get("valor")):
        return None
    return {
        "valor": _serializar(info.get("valor")),
        "status": "derivado",
        "fonte": "calculo_derivado",
        "evidencia": info.get("motivo") or f"{info.get('formula')}: {info.get('valor')}",
        "match_method": "calculo_auditavel",
        "match_confidence": info.get("derivation_confidence", 0.75),
        "observed": False,
        "motivo": info.get("motivo") or "campo calculado a partir de insumos reais rastreaveis",
        "formula": info.get("formula"),
        "insumos": info.get("insumos", {}),
        "fontes_insumos": info.get("fontes_insumos", {}),
    }


def _valor_observado(oferta: Oferta, campo: str):
    meta = oferta.metadata_json if isinstance(oferta.metadata_json, dict) else {}
    if campo == "perfil_produto":
        return PERFIS_PRODUTO.get(_produto(oferta))
    if campo == "fonte_original":
        return oferta.fonte
    if campo == "cnpj":
        return meta.get("cnpj") or meta.get("cnpj_emissor") or meta.get("cnpj_fundo")
    if campo in {
        "razao_social_cnpj",
        "nome_fantasia",
        "situacao_cadastral",
        "data_inicio_atividade",
        "natureza_juridica",
        "cnae_fiscal_descricao",
        "municipio",
        "uf",
        "endereco",
        "email",
        "telefone",
        "regime_distribuicao",
        "mercado_negociacao",
        "destinacao_recursos",
        "quantidade_total",
        "valor_total",
        "valor_nominal",
        "numero_cotas",
        "patrimonio_liquido",
        "documentos_analisados",
    }:
        return meta.get(campo)
    if campo in {
        "garantia",
        "lastro",
        "custodiante",
        "escriturador",
        "inicio_reserva",
        "fim_reserva",
        "liquidacao",
        "rating_agencia",
        "subordinacao",
    }:
        valor = meta.get(campo) or meta.get(campo + "s") or meta.get("garantias")
        return valor
    if campo == "id_requerimento":
        return meta.get("id_requerimento")
    if campo == "documentos_vinculados":
        total = meta.get("documentos_vinculados") or meta.get("documentos_count")
        return f"{total} documento(s)" if total else None
    if campo == "fontes_expandidas":
        fontes = meta.get("fontes_expandidas") or meta.get("fontes_consultadas")
        return fontes if _preenchido(fontes) else None
    if campo == "lacunas":
        lacunas = meta.get("lacuna_motivos") or {}
        return lacunas if lacunas else None
    if campo == "match_confidence":
        return getattr(oferta, "score_confianca", None)
    if campo == "status_geral":
        return meta.get("status_qualidade") or getattr(oferta, "qualidade_dados", None)
    if campo == "campos_por_status":
        return None
    if campo in {
        "percentual_campos_derivados",
        "percentual_campos_observados",
        "percentual_campos_conectados",
        "source_rank_medio",
        "score_confianca_dados",
        "valor_patrimonial_por_cota",
        "taxa_bruta_equivalente",
        "prazo_meses",
        "prazo_anos",
    }:
        return meta.get(campo)
    if campo in ATRIBUTOS_OFERTA:
        return getattr(oferta, campo, None)
    return None


def _conectar_flexivel(oferta: Oferta, campo: str, pares: list[Oferta]):
    if campo in {"benchmark_contextual", "pares_comparaveis", "prioridade_comercial", "tese_comercial", "proximas_acoes"}:
        return None
    candidatos = [p for p in pares if p.id != oferta.id]
    if not candidatos:
        return None
    compativeis = [p for p in candidatos if _mesmo_emissor(oferta, p)] or [p for p in candidatos if p.fonte == oferta.fonte]
    valores = [getattr(p, campo, None) for p in compativeis if campo in ATRIBUTOS_OFERTA and _preenchido(getattr(p, campo, None))]
    if not valores:
        return None
    comum, total = Counter(valores).most_common(1)[0]
    if campo in CRITICOS and total < 2:
        return None
    return comum


def _inferir_contextual(oferta: Oferta, campo: str, pares: list[Oferta], macro: dict[str, Any]):
    produto = _produto(oferta)
    if campo == "benchmark_contextual":
        return _benchmark(produto, macro)
    if campo == "pares_comparaveis":
        codigos = [p.codigo or p.id for p in pares if p.id != oferta.id and (p.codigo or p.id)]
        return codigos[:5] or ["Sem pares diretos suficientes; comparar por produto e fonte."]
    if campo == "prioridade_comercial":
        score = oferta.score_atratividade
        if score is None:
            return "Prioridade a revisar apos consolidacao de dados observados."
        return "Alta" if score >= 70 else "Media" if score >= 45 else "Baixa"
    if campo == "tese_comercial":
        return _tese_comercial(produto, macro)
    if campo == "proximas_acoes":
        return _proximas_acoes(oferta)
    if campo == "campos_por_status":
        return "Calculado no resumo do complemento apos preenchimento das areas."
    if campo == "status_geral":
        return "Complemento completo com campos observados, conectados, inferidos ou indisponiveis auditados."
    if campo == "lacunas":
        return "Sem lacunas silenciosas; campos sem evidencia ficam marcados como indisponiveis."
    if campo == "documentos_vinculados":
        return "Documentos oficiais e complementares buscados quando disponiveis."
    if campo == "fontes_expandidas":
        return _fontes_para_lacunas(oferta)
    if campo in {"inicio_reserva", "fim_reserva", "liquidacao"}:
        return "Cronograma nao observado; acompanhar documentos de inicio, encerramento e comunicados."
    if campo in {"garantia", "lastro"}:
        return _lastro_contextual(produto)
    if campo == "publico_alvo":
        return "Publico-alvo deve ser confirmado no prospecto, lamina ou documento da oferta."
    if campo == "status_ciclo":
        return "Ciclo nao observado; acompanhar CVM/SRE, coordenador e documentos da oferta."
    if campo == "perfil_produto":
        return PERFIS_PRODUTO.get(produto, "Produto de mercado de capitais ou investimento.")
    if campo in {"fonte_original"}:
        return oferta.fonte or "Fonte original nao informada."
    if campo in CRITICOS:
        return None
    return None


def _benchmark(produto: str, macro: dict[str, Any]) -> str:
    if produto in {"cdb", "lci", "lca", "debenture", "debentures", "fidc"}:
        return f"CDI/SELIC como referencia; SELIC atual {_macro_valor(macro, 'selic_atual')}%."
    if produto in {"cri", "cra"}:
        return f"IPCA/CDI conforme estrutura; IPCA 12m {_macro_valor(macro, 'ipca_12m')}%."
    if produto in FII_PRODUTOS:
        return "Comparacao com pares de FII/FIAGRO, DY, P/VP e liquidez quando houver ticker validado."
    return "Comparacao por produto, fonte original e documentos publicos."


def _tese_comercial(produto: str, macro: dict[str, Any]) -> str:
    perfil = PERFIS_PRODUTO.get(produto, "Oferta com perfil a validar por documentos.")
    return f"{perfil} Usar como complemento comercial ate haver dado observado adicional."


def _proximas_acoes(oferta: Oferta) -> list[str]:
    termos = [oferta.emissor, oferta.codigo, oferta.isin, oferta.ticker, oferta.coordenador, oferta.produto]
    termos = [str(t) for t in termos if _preenchido(t)]
    base = " ".join(termos[:4]) or (oferta.produto or "oferta")
    return [
        f"Buscar documentos oficiais por: {base} prospecto lamina anuncio de inicio",
        "Validar campos criticos antes de materializar taxa, vencimento, rating, volume, ticker ou ISIN.",
        "Registrar fonte, evidencia e confianca para qualquer nova conexao.",
    ]


def _lastro_contextual(produto: str) -> str | None:
    if produto == "cri":
        return "Lastro imobiliario esperado para CRI; confirmar nos documentos da emissao."
    if produto == "cra":
        return "Lastro do agronegocio esperado para CRA; confirmar nos documentos da emissao."
    if produto == "fidc":
        return "Carteira de direitos creditorios esperada para FIDC; confirmar regulamento/prospecto."
    return None


def _nao_aplicavel(oferta: Oferta, campo: str) -> bool:
    produto = _produto(oferta)
    if produto not in FII_PRODUTOS and campo in AREA_FIELDS["fii_indicadores"]:
        return True
    if produto in FII_PRODUTOS and campo in {"taxa_cdi", "taxa_ipca", "taxa_pre", "percentual_cdi", "taxa_liquida", "taxa_bruta_equivalente"}:
        return True
    return False


def _metricas_areas(areas: dict[str, dict[str, Any]]) -> dict[str, Any]:
    status = Counter()
    total_campos = 0
    campos_observados = 0
    campos_resolvidos = 0
    confiancas = []
    for area in areas.values():
        for campo in area["campos"].values():
            total_campos += 1
            status[campo["status"]] += 1
            campos_observados += 1 if campo["observed"] else 0
            if campo["status"] not in ("indisponivel", "nao_aplicavel"):
                campos_resolvidos += 1
            confiancas.append(float(campo.get("match_confidence") or 0))
    areas_completas = sum(1 for area in areas.values() if area.get("observados", 0) > 0)
    areas_vazias = sum(1 for area in areas.values() if area.get("status") == "vazia")
    return {
        "total_areas": len(areas),
        "areas_completas": areas_completas,
        "areas_vazias": areas_vazias,
        "percentual_areas_completas": round(areas_completas / len(areas), 4) if areas else 0,
        "total_campos": total_campos,
        "campos_observados": campos_observados,
        "percentual_campos_observados": round(campos_observados / total_campos, 4) if total_campos else 0,
        "campos_resolvidos": campos_resolvidos,
        "percentual_campos_resolvidos": round(campos_resolvidos / total_campos, 4) if total_campos else 0,
        "percentual_campos_derivados": round(status.get("derivado", 0) / total_campos, 4) if total_campos else 0,
        "percentual_campos_indisponiveis": round(status.get("indisponivel", 0) / total_campos, 4) if total_campos else 0,
        "campos_por_status": dict(sorted(status.items())),
        "match_confidence": round(mean(confiancas), 3) if confiancas else 0.0,
    }


def _compat_campos(areas: dict[str, dict[str, Any]]) -> dict[str, dict[str, Any]]:
    campos = {}
    for area_nome, area in areas.items():
        for campo, info in area["campos"].items():
            chave = campo if campo not in campos else f"{area_nome}.{campo}"
            campos[chave] = info
    return campos


def _areas_esperadas(produto: str) -> list[str]:
    areas = list(AREAS_BASE)
    if produto in FII_PRODUTOS:
        areas.append("fii_indicadores")
    return areas


def _fontes_para_lacunas(oferta: Oferta) -> list[str]:
    produto = _produto(oferta)
    fontes = ["CVM Ofertas Publicas", "CVM SRE", "CVM IPE", "documentos oficiais da oferta"]
    if produto in FII_PRODUTOS:
        fontes.extend(["B3 Fundos Listados", "CVM Informe Mensal FII", "Fundamentus apos ticker validado"])
    if produto in {"cri", "cra", "securitizacao"}:
        fontes.extend(["securitizadora", "agencia de rating", "coordenador lider"])
    if produto in {"debenture", "debentures"}:
        fontes.extend(["ANBIMA", "RI do emissor", "agencia de rating", "coordenador lider"])
    fontes.extend(["plataformas publicas", "site do emissor/gestor/administrador"])
    return fontes


def _motivo_indisponivel(oferta: Oferta, campo: str) -> str:
    if campo == "ticker":
        return "ticker nao observado em documento oficial, B3 ou fonte publica com vinculo forte"
    if campo in CRITICOS:
        return f"{campo} nao observado com evidencia forte suficiente; nao materializado para evitar dado incorreto"
    return f"{campo} nao observado apos fontes atuais; manter busca complementar por lacuna"


def _fonte_campo(oferta: Oferta, campo: str) -> str:
    meta = oferta.metadata_json if isinstance(oferta.metadata_json, dict) else {}
    campo_fontes = meta.get("campo_fontes") or {}
    info = campo_fontes.get(campo) if isinstance(campo_fontes, dict) else None
    if isinstance(info, dict) and info.get("fonte"):
        return str(info["fonte"])
    fontes_fii = meta.get("fontes_indicadores_fii") or {}
    if isinstance(fontes_fii, dict) and fontes_fii.get(campo):
        return str(fontes_fii[campo])
    return "oferta_materializada"


def _pares_por_produto(ofertas: list[Oferta]) -> dict[str, list[Oferta]]:
    grupos: dict[str, list[Oferta]] = {}
    for oferta in ofertas:
        grupos.setdefault(_produto(oferta), []).append(oferta)
    return grupos


def _mesmo_emissor(a: Oferta, b: Oferta) -> bool:
    ea = _normalizar_texto(a.emissor)
    eb = _normalizar_texto(b.emissor)
    return bool(ea and eb and (ea == eb or ea in eb or eb in ea))


def _produto(oferta: Oferta) -> str:
    return _normalizar_texto(oferta.produto)


def _normalizar_texto(valor: Any) -> str:
    return str(valor or "").strip().lower().replace(" ", "_")


def _preenchido(valor: Any) -> bool:
    if valor is None:
        return False
    if isinstance(valor, str):
        return valor.strip() != ""
    if isinstance(valor, (list, tuple, set, dict)):
        return len(valor) > 0
    return True


def _macro_valor(macro: dict[str, Any], chave: str) -> str:
    valor = macro.get(chave)
    return str(valor) if valor not in (None, "") else "N/D"


def _serializar(valor: Any) -> Any:
    if isinstance(valor, (datetime, date)):
        return valor.isoformat()
    return valor
