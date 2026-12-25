"""The report in numbers: each run measured from its audit log and final society, runs
summarized per condition, and reflection shows up only where it was on."""

import pytest

from src.domain.society.audit import AuditEntry, Stage
from src.domain.society.run_report import (
    ALLOWED,
    BLOCKED,
    METRICS,
    REFLECTIONS,
    SPEECHES,
    Run,
    markdown,
    measure,
    summarize,
)
from src.domain.society.sim_time import SimTime
from src.run_society_report import WITH_REFLECTION, WITHOUT_REFLECTION, play

NOON = SimTime(1, 12 * 60)


def entry(stage: Stage, **data: str) -> AuditEntry:
    return AuditEntry(1, NOON, stage, "eva", "x", data)


def test_counts_come_from_the_audit_log() -> None:
    entries = [
        entry(Stage.VERDICT, allowed="true"),
        entry(Stage.VERDICT, allowed="true"),
        entry(Stage.VERDICT, allowed="false"),
        entry(Stage.SPEECH),
    ]
    run = measure("r", "c", entries, {})
    assert (run.values[ALLOWED.key], run.values[BLOCKED.key], run.values[SPEECHES.key]) == (2, 1, 1)


def test_every_metric_is_measured_even_with_no_animals() -> None:
    run = measure("r", "c", [], {})
    assert sorted(run.values) == sorted(m.key for m in METRICS)


def test_the_summary_gives_mean_deviation_and_range() -> None:
    runs = [Run(str(v), "c", {m.key: v for m in METRICS}) for v in (1.0, 2.0, 3.0)]
    first = summarize(runs)[0]
    assert (first.mean, first.stdev, first.low, first.high) == (2.0, 1.0, 1.0, 3.0)


def test_one_run_has_no_deviation() -> None:
    assert summarize([Run("r", "c", {m.key: 5.0 for m in METRICS})])[0].stdev == 0.0


@pytest.fixture(scope="module")
def both() -> list[Run]:
    return play([1, 2], reflection_both_ways=True)


def test_reflections_appear_only_with_reflection_on(both: list[Run]) -> None:
    by_condition = {
        c: {r.values[REFLECTIONS.key] > 0 for r in both if r.condition == c}
        for c in (WITH_REFLECTION, WITHOUT_REFLECTION)
    }
    assert by_condition == {WITH_REFLECTION: {True}, WITHOUT_REFLECTION: {False}}


def test_the_same_seeds_give_the_same_report(both: list[Run]) -> None:
    assert markdown(both) == markdown(play([1, 2], reflection_both_ways=True))


def test_the_report_has_a_column_per_condition_and_per_run(both: list[Run]) -> None:
    report = markdown(both)
    assert (
        f"| metrica | {WITH_REFLECTION} (media ± desvio) | {WITHOUT_REFLECTION} (media ± desvio) |"
        in report
    )
    assert "| seed 1 (com reflexao) | seed 2 (com reflexao) | seed 1 (sem reflexao) |" in report
