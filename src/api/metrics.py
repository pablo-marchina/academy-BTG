from __future__ import annotations

import time

from prometheus_client import REGISTRY, Counter, Gauge, Histogram, generate_latest


def _metric_existente(nome: str):
    coletores = getattr(REGISTRY, "_names_to_collectors", {})
    candidatos = [nome]
    if nome.endswith("_total"):
        candidatos.append(nome.removesuffix("_total"))
    for candidato in candidatos:
        coletor = coletores.get(candidato)
        if coletor is not None:
            return coletor
    return None


def _counter(nome: str, descricao: str, labels: list[str]):
    return _metric_existente(nome) or Counter(nome, descricao, labels)


def _gauge(nome: str, descricao: str, labels: list[str] | None = None):
    return _metric_existente(nome) or Gauge(nome, descricao, labels or [])


def _histogram(nome: str, descricao: str, buckets: list[int]):
    return _metric_existente(nome) or Histogram(nome, descricao, buckets=buckets)


oferta_coletadas = _counter("btg_ofertas_coletadas_total", "Total de ofertas coletadas", ["fonte"])
pipeline_duration = _histogram(
    "btg_pipeline_duration_seconds",
    "Duracao do pipeline",
    buckets=[10, 30, 60, 120, 300, 600, 1800],
)
pipeline_errors = _counter("btg_pipeline_errors_total", "Erros no pipeline", ["node"])
score_distribution = _gauge("btg_score_atual", "Score atual das ofertas", ["produto"])
ultima_coleta = _gauge("btg_ultima_coleta_timestamp", "Timestamp da ultima coleta")


def export_metrics():
    return generate_latest(REGISTRY)


def registrar_coleta(fonte: str):
    oferta_coletadas.labels(fonte=fonte).inc()


def registrar_erro(node: str):
    pipeline_errors.labels(node=node).inc()


def registrar_duracao(segundos: float):
    pipeline_duration.observe(segundos)


def registrar_ultima_coleta():
    ultima_coleta.set(time.time())
