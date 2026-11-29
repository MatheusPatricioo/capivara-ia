import pytest

from src.evals.eval_report import ReportHeader, render_report
from src.evals.reviewer_eval import (
    ReviewerCase,
    ReviewerCaseSet,
    ReviewerRun,
    ReviewerSummary,
    run_reviewer_case,
    sweep_thresholds,
)
from src.infrastructure.settings import PROJECT_ROOT
from tests.fakes.source_reviewers import (
    APPROVING,
    REJECTING,
    BrokenSourceReviewer,
    CannedSourceReviewer,
)

MIN_SUPPORTED_SHARE = 0.75
REVIEWER_CASES = PROJECT_ROOT / "brain" / "evals" / "datasets" / "reviewer_cases.json"
HEADER = ReportHeader("Evals", "qwen2.5:7b", "nomic-embed-text", 1)


def a_case(should_pass: bool) -> ReviewerCase:
    return ReviewerCase(
        name="vaga-lumes" if should_pass else "vaga-lumes-inventado",
        should_pass=should_pass,
        sources="Fireflies\nhttps://example.com/f\nLight comes from a chemical reaction.",
        title="Vaga-lumes",
        topic="insetos",
        summary="A luz vem de uma reação química.",
    )


@pytest.fixture
def faithful_case() -> ReviewerCase:
    return a_case(should_pass=True)


@pytest.fixture
def invented_case() -> ReviewerCase:
    return a_case(should_pass=False)


def test_the_dataset_has_faithful_and_invented_drafts() -> None:
    cases = ReviewerCaseSet.load(REVIEWER_CASES).cases

    assert {case.should_pass for case in cases} == {True, False}


def test_shows_the_reviewer_the_case_sources(faithful_case: ReviewerCase) -> None:
    reviewer = CannedSourceReviewer(APPROVING)

    run_reviewer_case(faithful_case, reviewer, MIN_SUPPORTED_SHARE)

    assert reviewer.reviewed[0][1] == faithful_case.sources


def test_letting_a_faithful_draft_through_is_right(faithful_case: ReviewerCase) -> None:
    run = run_reviewer_case(faithful_case, CannedSourceReviewer(APPROVING), MIN_SUPPORTED_SHARE)

    assert run.is_right


def test_stopping_an_invented_draft_is_right(invented_case: ReviewerCase) -> None:
    run = run_reviewer_case(invented_case, CannedSourceReviewer(REJECTING), MIN_SUPPORTED_SHARE)

    assert run.is_right


def test_stopping_a_faithful_draft_is_wrong(faithful_case: ReviewerCase) -> None:
    run = run_reviewer_case(faithful_case, CannedSourceReviewer(REJECTING), MIN_SUPPORTED_SHARE)

    assert not run.is_right


def test_no_verdict_is_never_right(invented_case: ReviewerCase) -> None:
    run = run_reviewer_case(invented_case, BrokenSourceReviewer(), MIN_SUPPORTED_SHARE)

    assert run.passed_review is None
    assert not run.is_right


def test_the_summary_counts_caught_and_wrongly_stopped_drafts(
    faithful_case: ReviewerCase, invented_case: ReviewerCase
) -> None:
    runs = [
        ReviewerRun(invented_case, False, 0.0, ("inventado",)),
        ReviewerRun(faithful_case, False, 0.5, ("sem citação",)),
        ReviewerRun(faithful_case, True, 1.0, ()),
    ]

    assert ReviewerSummary.of(runs) == ReviewerSummary(
        invented_caught=1, invented_total=1, faithful_rejected=1, faithful_total=2, no_verdict=0
    )


def test_the_report_has_a_reviewer_section(invented_case: ReviewerCase) -> None:
    run = ReviewerRun(invented_case, False, 0.0, ("inventado",))

    report = render_report(HEADER, [], [], [], [run])

    assert "| Rascunhos com fato inventado barrados | 1/1 (100%) |" in report


def test_the_sweep_shows_what_each_limit_would_decide(
    faithful_case: ReviewerCase, invented_case: ReviewerCase
) -> None:
    runs = [
        ReviewerRun(invented_case, False, 0.25, ("inventado",)),
        ReviewerRun(faithful_case, False, 0.67, ("achei lindo",)),
    ]

    at_half = next(
        outcome for outcome in sweep_thresholds(runs) if outcome.min_supported_share == 0.5
    )

    assert (at_half.invented_caught, at_half.faithful_rejected) == (1, 0)
