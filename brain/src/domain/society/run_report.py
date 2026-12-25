"""A report in numbers, as in the Stanford generative agents study: the same garden played
several times (seeds, with or without reflection) and measured the same way, so runs and
conditions can be compared side by side.

Counts come from the audit log; the rest from the society at the end of the run.
"""

import statistics
from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from src.domain.society.audit import AuditEntry, Stage
from src.domain.society.profile import AgentProfile


@dataclass(frozen=True)
class Metric:
    key: str
    label: str


EVENTS = Metric("eventos", "eventos do mundo")
ACTIONS = Metric("acoes", "acoes tentadas")
ALLOWED = Metric("acoes_permitidas", "acoes permitidas pelas regras")
BLOCKED = Metric("acoes_bloqueadas", "acoes bloqueadas pelas regras")
SPEECHES = Metric("falas", "falas")
OMISSIONS = Metric("omissoes", "omissoes ao recontar")
REFLECTIONS = Metric("reflexoes", "reflexoes (hipoteses)")
BELIEFS = Metric("crencas_formadas", "crencas formadas ou revistas")
CURRENT_BELIEFS = Metric("crencas_atuais", "crencas atuais no fim")
PLAN_CHANGES = Metric("mudancas_de_plano", "mudancas de plano")
FEAR = Metric("medo_medio", "medo medio no fim")
CURIOSITY = Metric("curiosidade_media", "curiosidade media no fim")
TRUST = Metric("confianca_media", "confianca media entre os bichos no fim")
METRICS = (
    EVENTS, ACTIONS, ALLOWED, BLOCKED, SPEECHES, OMISSIONS, REFLECTIONS,
    BELIEFS, CURRENT_BELIEFS, PLAN_CHANGES, FEAR, CURIOSITY, TRUST,
)  # fmt: skip


@dataclass(frozen=True)
class Run:
    label: str
    condition: str
    values: Mapping[str, float]


@dataclass(frozen=True)
class Summary:
    metric: Metric
    mean: float
    stdev: float
    low: float
    high: float


def measure(
    label: str,
    condition: str,
    entries: Sequence[AuditEntry],
    profiles: Mapping[str, AgentProfile],
) -> Run:
    def count(stage: Stage) -> float:
        return float(sum(e.stage is stage for e in entries))

    verdicts = [e for e in entries if e.stage is Stage.VERDICT]
    animals = list(profiles.values())
    relations = [
        r.trusts for p in animals for other, r in p.relations.items() if other != p.agent_id
    ]
    values = {
        EVENTS.key: count(Stage.EVENT),
        ACTIONS.key: count(Stage.ACTION),
        ALLOWED.key: float(sum(e.data.get("allowed") == "true" for e in verdicts)),
        BLOCKED.key: float(sum(e.data.get("allowed") == "false" for e in verdicts)),
        SPEECHES.key: count(Stage.SPEECH),
        OMISSIONS.key: count(Stage.OMISSION),
        REFLECTIONS.key: count(Stage.REFLECTION),
        BELIEFS.key: count(Stage.BELIEF),
        CURRENT_BELIEFS.key: float(sum(len(p.current_beliefs()) for p in animals)),
        PLAN_CHANGES.key: float(sum(c.layer == "plan" for p in animals for c in p.changes)),
        FEAR.key: _mean([p.emotion.fear for p in animals]),
        CURIOSITY.key: _mean([p.emotion.curiosity for p in animals]),
        TRUST.key: _mean(relations),
    }
    return Run(label, condition, values)


def summarize(runs: Sequence[Run]) -> list[Summary]:
    """Mean, standard deviation (0 for one run), lowest and highest of each metric."""
    summaries = []
    for metric in METRICS:
        values = [run.values[metric.key] for run in runs]
        stdev = statistics.stdev(values) if len(values) > 1 else 0.0
        summaries.append(Summary(metric, statistics.fmean(values), stdev, min(values), max(values)))
    return summaries


def markdown(runs: Sequence[Run]) -> str:
    """Each condition's summary, then every run, as Markdown tables."""
    conditions = list(dict.fromkeys(run.condition for run in runs))
    lines = ["## Resumo por condicao", ""]
    lines.append("| metrica | " + " | ".join(f"{c} (media ± desvio)" for c in conditions) + " |")
    lines.append("|---|" + "---|" * len(conditions))
    by_condition = {c: summarize([r for r in runs if r.condition == c]) for c in conditions}
    for index, metric in enumerate(METRICS):
        cells = [_pm(by_condition[c][index]) for c in conditions]
        lines.append(f"| {metric.label} | " + " | ".join(cells) + " |")
    lines += ["", "## Cada rodada", ""]
    lines.append("| metrica | " + " | ".join(run.label for run in runs) + " |")
    lines.append("|---|" + "---|" * len(runs))
    for metric in METRICS:
        lines.append(
            f"| {metric.label} | "
            + " | ".join(_number(run.values[metric.key]) for run in runs)
            + " |"
        )
    return "\n".join(lines) + "\n"


def _pm(summary: Summary) -> str:
    spread = f"{_number(summary.low)} a {_number(summary.high)}"
    return f"{_number(summary.mean)} ± {_number(summary.stdev)} ({spread})"


def _number(value: float) -> str:
    return str(int(value)) if value.is_integer() else f"{value:.2f}"


def _mean(values: Sequence[float]) -> float:
    return statistics.fmean(values) if values else 0.0
