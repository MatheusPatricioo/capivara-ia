from pathlib import Path

import pytest

from src.domain.language_model import ChatMessage, LanguageModelError, StructuredReply
from src.evals.eval_report import ReportHeader, render_report
from src.evals.faithfulness_judge import FaithfulnessJudge
from src.evals.reflection_eval import (
    CaseDiscovery,
    ReflectionCase,
    ReflectionCaseSet,
    ReflectionRun,
    ReflectionSummary,
    run_reflection_case,
)

HEADER = ReportHeader("Evals", "qwen", "nomic", repeats=1)
DATASET = Path(__file__).parents[2] / "evals" / "datasets" / "reflection_cases.json"


class ScriptedModel:
    """Answers the reflection with its own data, and the judge with an empty verdict."""

    def __init__(self, reflections: list[dict[str, object]]) -> None:
        self._reflections = reflections

    def complete_json(
        self, messages: list[ChatMessage], schema: dict[str, object]
    ) -> StructuredReply:
        if "reflections" in str(schema):
            return StructuredReply(data={"reflections": self._reflections})
        return StructuredReply(data={"claims": []})


class OfflineModel:
    def complete_json(
        self, messages: list[ChatMessage], schema: dict[str, object]
    ) -> StructuredReply:
        raise LanguageModelError("connection refused")


@pytest.fixture
def group_case() -> ReflectionCase:
    return ReflectionCase(
        name="grupo",
        discoveries=[
            CaseDiscovery(title="Lobos", topic="animais", summary="Caçam em matilha."),
            CaseDiscovery(title="Abelhas", topic="insetos", summary="Dançam para a colmeia."),
        ],
    )


def run_with(case: ReflectionCase, *reflections: dict[str, object]) -> ReflectionRun:
    model = ScriptedModel(list(reflections))
    return run_reflection_case(case, model, "Reflect.", FaithfulnessJudge(model, "Judge."))


def test_the_dataset_loads() -> None:
    assert ReflectionCaseSet.load(DATASET).cases


def test_a_reflection_citing_two_discoveries_connects(group_case: ReflectionCase) -> None:
    run = run_with(group_case, {"insight": "Juntos eles se viram melhor.", "based_on": [1, 2]})

    assert run.judged[0].connects


def test_a_reflection_citing_one_discovery_does_not_connect(group_case: ReflectionCase) -> None:
    run = run_with(group_case, {"insight": "Lobos caçam juntos.", "based_on": [1]})

    assert not run.judged[0].connects


def test_an_offline_model_is_a_failed_run(group_case: ReflectionCase) -> None:
    model = OfflineModel()

    run = run_reflection_case(group_case, model, "Reflect.", FaithfulnessJudge(model, "Judge."))

    assert run.failed


def test_the_summary_counts_the_runs_with_a_reflection(group_case: ReflectionCase) -> None:
    runs = [
        run_with(group_case, {"insight": "Juntos eles se viram melhor.", "based_on": [1, 2]}),
        run_with(group_case),
    ]

    assert ReflectionSummary.of(runs).runs_with_reflection == 1


def test_the_report_shows_each_reflection_with_its_case(group_case: ReflectionCase) -> None:
    run = run_with(group_case, {"insight": "Juntos eles se viram melhor.", "based_on": [1, 2]})

    report = render_report(HEADER, [], [], reflection_runs=[run])

    assert "- grupo (01.md, 02.md): Juntos eles se viram melhor." in report


def test_a_broken_judge_leaves_the_reflection_without_verdict(
    group_case: ReflectionCase,
) -> None:
    reflecting = ScriptedModel([{"insight": "Juntos eles se viram melhor.", "based_on": [1, 2]}])
    broken_judge = FaithfulnessJudge(OfflineModel(), "Judge.")

    run = run_reflection_case(group_case, reflecting, "Reflect.", broken_judge)

    assert run.judged[0].verdict is None
