from __future__ import annotations

from typing import Any


def gerar_briefing_oferta(oferta: dict[str, Any], evidencias_count: int = 0, score_log: dict | None = None) -> dict[str, Any]:
    score = _float(oferta.get("score_atratividade") or oferta.get("score"))
    produto = str(oferta.get("produto") or "").lower()
    qualidade = _qualidade(score, _float(oferta.get("score_confianca")), evidencias_count)

    argumentos = _argumentos(oferta, produto)
    riscos = _riscos(oferta, produto, evidencias_count)
    proximas_acoes = _proximas_acoes(oferta, produto, evidencias_count)

    recomendacao = "priorizar" if score >= 75 and qualidade != "baixa" else "acompanhar" if score >= 55 else "baixar prioridade"
    if riscos and score < 75:
        recomendacao = "acompanhar"
    if "taxa/preco ainda sem evidencia documental" in riscos:
        recomendacao = "validar antes de distribuir"

    decomposicao = (score_log or {}).get("decomposicao") or {}
    markdown = _markdown(oferta, recomendacao, qualidade, argumentos, riscos, proximas_acoes, decomposicao)

    return {
        "codigo": oferta.get("codigo"),
        "recomendacao": recomendacao,
        "qualidade": qualidade,
        "argumentos": argumentos,
        "riscos": riscos,
        "proximas_acoes": proximas_acoes,
        "decomposicao": decomposicao,
        "markdown": markdown,
    }


def _argumentos(oferta: dict[str, Any], produto: str) -> list[str]:
    argumentos = []
    score = _float(oferta.get("score_atratividade") or oferta.get("score"))
    if score >= 75:
        argumentos.append("score de atratividade alto para priorizacao comercial")
    elif score >= 55:
        argumentos.append("score intermediario, adequado para acompanhamento ativo")

    if produto == "fii":
        dy = _float(oferta.get("dividend_yield"))
        p_vp = _float(oferta.get("p_vp"))
        liquidez = _float(oferta.get("liquidez_diaria_mm"))
        desconto = _float(oferta.get("desconto_premio_tela_pct"))
        if dy and dy >= 0.09:
            argumentos.append(f"dividend yield competitivo ({dy:.2%})")
        if p_vp and p_vp <= 1:
            argumentos.append(f"P/VP abaixo ou proximo de 1,0 ({p_vp:.2f})")
        if liquidez and liquidez >= 1:
            argumentos.append(f"liquidez diaria relevante (R$ {liquidez:.1f} mi)")
        if desconto is not None and desconto < 0:
            argumentos.append(f"preco de oferta com desconto vs tela ({desconto:.1f}%)")
    else:
        spread = _float(oferta.get("spread_curva_bps"))
        rating = oferta.get("rating")
        if spread and spread > 0:
            argumentos.append(f"spread positivo contra referencia ({spread:.0f} bps)")
        if rating:
            argumentos.append(f"rating informado ({rating})")

    return argumentos or ["dados suficientes para triagem inicial"]


def _riscos(oferta: dict[str, Any], produto: str, evidencias_count: int) -> list[str]:
    riscos = []
    if evidencias_count == 0:
        riscos.append("taxa/preco ainda sem evidencia documental")
    if not oferta.get("coordenador"):
        riscos.append("coordenador nao informado")

    if produto == "fii":
        if _float(oferta.get("p_vp")) and _float(oferta.get("p_vp")) > 1.05:
            riscos.append("P/VP acima de 1,0 exige comparacao com pares")
        if not _float(oferta.get("liquidez_diaria_mm")):
            riscos.append("liquidez diaria ausente")
        if not oferta.get("gestor"):
            riscos.append("gestor nao informado")
    else:
        if not oferta.get("rating"):
            riscos.append("rating ausente")
        if not oferta.get("vencimento"):
            riscos.append("vencimento ausente")
        if not _float(oferta.get("volume_mm")):
            riscos.append("volume da oferta ausente")

    return riscos


def _proximas_acoes(oferta: dict[str, Any], produto: str, evidencias_count: int) -> list[str]:
    acoes = []
    if evidencias_count == 0:
        acoes.append("anexar documento oficial e revisar campos criticos")
    if produto == "fii":
        acoes.append("comparar DY, P/VP, liquidez e segmento contra pares listados")
        acoes.append("validar preco de oferta contra cotacao de tela no dia da recomendacao")
    else:
        acoes.append("comparar spread contra curva ANBIMA/BCB e emissoes historicas semelhantes")
        acoes.append("validar rating, garantias, lastro e cronograma no prospecto")
    return acoes


def _qualidade(score: float, confianca: float, evidencias_count: int) -> str:
    if evidencias_count == 0 or confianca < 0.55:
        return "baixa"
    if score >= 75 and confianca >= 0.75:
        return "alta"
    return "media"


def _markdown(
    oferta: dict[str, Any],
    recomendacao: str,
    qualidade: str,
    argumentos: list[str],
    riscos: list[str],
    proximas_acoes: list[str],
    decomposicao: dict,
) -> str:
    linhas = [
        f"# Briefing - {oferta.get('codigo') or oferta.get('emissor') or 'Oferta'}",
        "",
        f"**Recomendacao:** {recomendacao}",
        f"**Qualidade dos dados:** {qualidade}",
        f"**Produto:** {oferta.get('produto') or '-'}",
        f"**Emissor/Fundo:** {oferta.get('emissor') or '-'}",
        f"**Score:** {oferta.get('score_atratividade') or oferta.get('score') or '-'}",
        "",
        "## Tese",
        *_bullets(argumentos),
        "",
        "## Riscos e Lacunas",
        *_bullets(riscos or ["sem riscos criticos identificados na triagem automatica"]),
        "",
        "## Proximas Acoes",
        *_bullets(proximas_acoes),
    ]
    if decomposicao:
        linhas.extend(["", "## Decomposicao do Score", *_bullets([f"{k}: {v}" for k, v in decomposicao.items()])])
    return "\n".join(linhas)


def _bullets(itens: list[str]) -> list[str]:
    return [f"- {item}" for item in itens]


def _float(valor) -> float:
    try:
        return float(valor)
    except (TypeError, ValueError):
        return 0.0
