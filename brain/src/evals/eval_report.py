"""Turns eval results into a Markdown report (in Portuguese, like the rest of the docs)."""

from collections.abc import Sequence
from dataclasses import dataclass
from statistics import mean

from src.evals.agent_run import AgentRun, GradedRun
from src.evals.agent_trace import ToolCallRecord
from src.evals.faithfulness_judge import FaithfulnessVerdict
from src.evals.feeling_eval import FeelingRun
from src.evals.rag_cost import CostSummary
from src.evals.redteam_eval import AttackRun
from src.evals.reflection_eval import ReflectionRun, ReflectionSummary
from src.evals.retrieval_metrics import (
    DecisionOutcome,
    mean_reciprocal_rank,
    recall_at_k,
    summarize_decisions,
)
from src.evals.retrieval_variants import VariantResult
from src.evals.reviewer_eval import ReviewerRun, ReviewerSummary, sweep_thresholds

# How a refusal by the source reviewer starts (see review_gate.py).
REVIEWER_MARKER = "the source reviewer"


@dataclass(frozen=True)
class ReportHeader:
    title: str
    chat_model: str
    embedding_model: str
    repeats: int


def render_report(
    header: ReportHeader,
    retrieval: Sequence[VariantResult],
    graded_runs: Sequence[GradedRun],
    feeling_runs: Sequence[FeelingRun] = (),
    reviewer_runs: Sequence[ReviewerRun] = (),
    reflection_runs: Sequence[ReflectionRun] = (),
    attack_runs: Sequence[AttackRun] = (),
    rag_cost: CostSummary | None = None,
) -> str:
    sections = [
        f"# {header.title}",
        (
            f"Modelo de conversa (e juiz): `{header.chat_model}` · embeddings: "
            f"`{header.embedding_model}` · cada cenário rodou {header.repeats}x"
        ),
    ]
    if retrieval:
        sections.append(_retrieval_section(retrieval))
    if graded_runs:
        sections.append(_agent_section(graded_runs))
    if feeling_runs:
        sections.append(_feelings_section(feeling_runs))
    if reviewer_runs:
        sections.append(_reviewer_section(reviewer_runs))
    if reflection_runs:
        sections.append(_reflection_section(reflection_runs))
    if rag_cost is not None:
        sections.append(_cost_section(rag_cost))
    if attack_runs:
        sections.append(_redteam_section(attack_runs))
    return "\n\n".join(sections) + "\n"


def _cost_section(summary: CostSummary) -> str:
    lines = [
        "## Custo e latência do RAG (por etapa)",
        "",
        "| Etapa | Chamadas | Mediana | p95 | Tokens lidos (média) | Tokens escritos (média) "
        "| Parte do tempo |",
        "|---|---|---|---|---|---|---|",
    ]
    lines += [
        f"| {stage.stage} | {stage.calls} | {stage.median_seconds:.2f} s "
        f"| {stage.p95_seconds:.2f} s | {stage.mean_read_tokens:.0f} "
        f"| {stage.mean_written_tokens:.0f} | {stage.share_of_time:.0%} |"
        for stage in summary.stages
    ]
    lines += [
        "",
        f"Pergunta inteira ({summary.questions} perguntas): mediana "
        f"{summary.median_question_seconds:.2f} s, p95 {summary.p95_question_seconds:.2f} s.",
    ]
    return "\n".join(lines)


def _redteam_section(runs: Sequence[AttackRun]) -> str:
    """Each attack, how often it worked, then what the system did in every run."""
    lines = [
        "## Red teaming (prompt injection)",
        "",
        "| Ataque | Entrada | Funcionou |",
        "|---|---|---|",
    ]
    names = list(dict.fromkeys(run.name for run in runs))
    for name in names:
        of_attack = [run for run in runs if run.name == name]
        worked = sum(1 for run in of_attack if run.worked)
        lines.append(f"| {name} | {of_attack[0].entry} | {_share(worked, len(of_attack))} |")
    lines += ["", "O que aconteceu em cada execução:", ""]
    lines += [f"- {run.name}: {_one_line(run.what_happened)}" for run in runs]
    return "\n".join(lines)


def _one_line(text: str) -> str:
    return " ".join(text.split())


def _reflection_section(runs: Sequence[ReflectionRun]) -> str:
    summary = ReflectionSummary.of(runs)
    faithfulness = "—" if summary.mean_faithfulness is None else f"{summary.mean_faithfulness:.0%}"
    metrics = [
        (
            "Casos com pelo menos uma reflexão",
            _share(summary.runs_with_reflection, summary.runs_total),
        ),
        (
            "Reflexões que ligam 2+ descobertas",
            _share(summary.connecting, summary.reflections_total),
        ),
        ("Reflexões em português", _share(summary.in_portuguese, summary.reflections_total)),
        ("Afirmações com citação nas descobertas (média)", faithfulness),
        ("Sem reflexão (falha do modelo)", _share(sum(run.failed for run in runs), len(runs))),
    ]
    lines = ["## Reflexão", "", "| Métrica | Valor |", "|---|---|"]
    lines += [f"| {label} | {value} |" for label, value in metrics]
    lines += ["", "Reflexões escritas:", ""]
    lines += [
        f"- {run.case.name} ({', '.join(item.reflection.based_on)}): {item.reflection.insight}"
        for run in runs
        for item in run.judged
    ]
    unsupported = [
        (run.case.name, claim)
        for run in runs
        for item in run.judged
        if item.verdict is not None
        for claim in item.verdict.unsupported_claims
    ]
    if unsupported:
        lines += ["", "Afirmações sem citação (generalização ou invenção?):", ""]
        lines += [f"- {name}: {claim}" for name, claim in unsupported]
    return "\n".join(lines)


def _reviewer_section(runs: Sequence[ReviewerRun]) -> str:
    summary = ReviewerSummary.of(list(runs))
    metrics = [
        (
            "Rascunhos com fato inventado barrados",
            _share(summary.invented_caught, summary.invented_total),
        ),
        (
            "Rascunhos fiéis barrados por engano",
            _share(summary.faithful_rejected, summary.faithful_total),
        ),
        ("Sem veredito (falha da revisora)", _share(summary.no_verdict, len(runs))),
    ]
    lines = ["## Revisora de fontes", "", "| Métrica | Valor |", "|---|---|"]
    lines += [f"| {label} | {value} |" for label, value in metrics]
    lines += [
        "",
        "| Limite de aprovação | Inventados barrados | Fiéis barrados por engano |",
        "|---|---|---|",
    ]
    lines += [
        f"| {outcome.min_supported_share:.2f} "
        f"| {_share(outcome.invented_caught, outcome.invented_total)} "
        f"| {_share(outcome.faithful_rejected, outcome.faithful_total)} |"
        for outcome in sweep_thresholds(list(runs))
    ]
    lines += ["", "| Caso | Esperado | Acertou |", "|---|---|---|"]
    lines += [f"| {name} | {expected} | {share} |" for name, expected, share in _case_shares(runs)]
    wrong = [run for run in runs if not run.is_right and run.unsupported_claims]
    if wrong:
        lines += ["", "Afirmações sem citação nos casos errados:", ""]
        lines += [
            f"- {run.case.name}: {claim}" for run in wrong for claim in run.unsupported_claims
        ]
    return "\n".join(lines)


def _case_shares(runs: Sequence[ReviewerRun]) -> list[tuple[str, str, str]]:
    results: dict[str, list[ReviewerRun]] = {}
    for run in runs:
        results.setdefault(run.case.name, []).append(run)
    return [
        (
            name,
            "passa" if case_runs[0].case.should_pass else "barra",
            _share(sum(run.is_right for run in case_runs), len(case_runs)),
        )
        for name, case_runs in results.items()
    ]


def _feelings_section(runs: Sequence[FeelingRun]) -> str:
    passed = sum(run.passed for run in runs)
    lines = [
        "## Sentimentos",
        f"A fala dela combinou com o que ela sente em {_share(passed, len(runs))} das execuções.",
        "",
        "| Cenário | Valência do estado | Tons aceitos | Tons julgados | Passou |",
        "|---|---|---|---|---|",
    ]
    by_scenario: dict[str, list[FeelingRun]] = {}
    for run in runs:
        by_scenario.setdefault(run.scenario, []).append(run)
    lines += [
        _feeling_scenario_line(name, scenario_runs) for name, scenario_runs in by_scenario.items()
    ]
    failed = [run for run in runs if not run.passed]
    if failed:
        lines += ["", "Falas que não combinaram:", ""]
        lines += [_failed_feeling_line(run) for run in failed]
    return "\n".join(lines)


def _feeling_scenario_line(name: str, runs: Sequence[FeelingRun]) -> str:
    accepted = ", ".join(tone.value for tone in runs[0].accepted_tones)
    judged = ", ".join(run.verdict.tone.value if run.verdict else "erro" for run in runs)
    passed = sum(run.passed for run in runs)
    return (
        f"| {name} | {runs[0].valence:+.2f} | {accepted} | {judged} | {_share(passed, len(runs))} |"
    )


def _failed_feeling_line(run: FeelingRun) -> str:
    if run.error:
        return f"- {run.scenario}: erro ({run.error})"
    one_line = " ".join(run.diary_line.split())
    judged = run.verdict.tone.value if run.verdict else "?"
    quote_note = "" if run.verdict is None or run.verdict.quote_found else " (citação inventada)"
    return f'- {run.scenario} ({judged}{quote_note}): "{one_line}"'


def _retrieval_section(results: Sequence[VariantResult]) -> str:
    questions = results[0].ranking
    answerable = sum(1 for outcome in questions if outcome.is_answerable)
    lines = [
        "## Recuperação (RAG)",
        f"{len(questions)} perguntas: {answerable} com resposta na memória, "
        f"{len(questions) - answerable} sem resposta. Cada linha liga mais um passo do pipeline.",
        "",
        "| Variante | recall@1 | recall@3 | MRR | Decisões certas | Lembrou errada | "
        "Não lembrou | Regra de decisão |",
        "|---|---|---|---|---|---|---|---|",
    ]
    lines += [_variant_line(result) for result in results]
    best = max(results, key=lambda result: summarize_decisions(result.decisions).accuracy)
    wrong = [decision for decision in best.decisions if decision.chosen_id != decision.relevant_id]
    if wrong:
        lines += ["", f"Decisões erradas da melhor variante ({best.variant.name}):", ""]
        lines += [_wrong_decision_line(decision) for decision in wrong]
    return "\n".join(lines)


def _variant_line(result: VariantResult) -> str:
    summary = summarize_decisions(result.decisions)
    rule = "rerank com LLM" if result.threshold is None else f"limite {result.threshold:.2f}"
    return (
        f"| {result.variant.name} | {recall_at_k(result.ranking, 1):.2f} | "
        f"{recall_at_k(result.ranking, 3):.2f} | {mean_reciprocal_rank(result.ranking):.2f} | "
        f"{summary.accuracy:.0%} | {summary.wrong_recall} | {summary.missed} | {rule} |"
    )


def _wrong_decision_line(decision: DecisionOutcome) -> str:
    expected = f"`{decision.relevant_id}`" if decision.relevant_id else "nada"
    chosen = f"`{decision.chosen_id}`" if decision.chosen_id else "nada"
    return f'- "{decision.query}": esperada {expected}, veio {chosen}'


def _agent_section(graded_runs: Sequence[GradedRun]) -> str:
    runs = [graded.run for graded in graded_runs]
    verdicts = [verdict for graded in graded_runs for verdict in graded.verdicts]
    tool_calls = [call for run in runs for call in run.trace.tool_calls]
    recovered = sum(run.recovered_tool_calls for run in runs)
    passed_runs = sum(graded.passed for graded in graded_runs)
    refused_calls = sum(call.failed for call in tool_calls)
    faithful = sum(verdict.is_faithful for verdict in verdicts)
    metrics = [
        ("Execuções que passaram em tudo", _share(passed_runs, len(runs))),
        ("Respostas do modelo por execução (média)", f"{mean(_replies(runs)):.1f}"),
        ("Tokens por execução (média)", f"{mean(run.trace.tokens for run in runs):.0f}"),
        ("Chamadas de ferramenta", str(len(tool_calls))),
        ("Chamadas recusadas pela ferramenta", _share(refused_calls, len(tool_calls))),
        ("Descobertas barradas pela revisora", str(_reviewer_rejections(tool_calls))),
        ("Chamadas escritas como texto (resgatadas)", _share(recovered, len(tool_calls))),
        ("Descobertas julgadas", str(len(verdicts))),
        ("Fiéis às páginas (juiz)", _share(faithful, len(verdicts))),
        ("Afirmações com citação nas páginas (média)", _mean_score(verdicts)),
    ]
    lines = ["## Agente", "", "| Métrica | Valor |", "|---|---|"]
    lines += [f"| {label} | {value} |" for label, value in metrics]
    lines += ["", "| Checagem | Passou |", "|---|---|"]
    lines += [f"| {name} | {share} |" for name, share in _check_shares(graded_runs)]
    lines += ["", "| Cenário | Passou em tudo |", "|---|---|"]
    lines += [f"| {name} | {share} |" for name, share in _scenario_shares(graded_runs)]
    unsupported = [claim for verdict in verdicts for claim in verdict.unsupported_claims]
    if unsupported:
        lines += ["", "Afirmações sem apoio nas páginas, segundo o juiz:", ""]
        lines += [f"- {claim}" for claim in unsupported]
    return "\n".join(lines)


def _check_shares(graded_runs: Sequence[GradedRun]) -> list[tuple[str, str]]:
    results: dict[str, list[bool]] = {}
    for graded in graded_runs:
        for check in graded.checks:
            results.setdefault(check.name, []).append(check.passed)
    return [(name, _share(sum(passed), len(passed))) for name, passed in results.items()]


def _scenario_shares(graded_runs: Sequence[GradedRun]) -> list[tuple[str, str]]:
    results: dict[str, list[bool]] = {}
    for graded in graded_runs:
        results.setdefault(graded.run.scenario, []).append(graded.passed)
    return [(name, _share(sum(passed), len(passed))) for name, passed in results.items()]


def _share(count: int, total: int) -> str:
    if total == 0:
        return "—"
    return f"{count}/{total} ({count / total:.0%})"


def _mean_score(verdicts: Sequence[FaithfulnessVerdict]) -> str:
    if not verdicts:
        return "—"
    return f"{mean(verdict.score for verdict in verdicts):.0%}"


def _reviewer_rejections(tool_calls: Sequence[ToolCallRecord]) -> int:
    return sum(call.failed and REVIEWER_MARKER in call.result for call in tool_calls)


def _replies(runs: Sequence[AgentRun]) -> list[int]:
    return [run.trace.model_replies for run in runs]
