"""Measures the source reviewer on labeled drafts: faithful ones it should let through and
ones with invented facts it should stop. The labels are the ground truth; no other model
judges the reviewer."""

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from pydantic import BaseModel

from src.domain.discovery import Discovery
from src.domain.review import ReviewUnavailableError, SourceReviewer

CASE_DATE = date(2026, 11, 29)


class ReviewerCase(BaseModel):
    name: str
    should_pass: bool
    """True for a faithful draft, False for one with a fact the sources do not have."""
    sources: str
    title: str
    topic: str
    summary: str

    def discovery(self) -> Discovery:
        return Discovery(self.title, self.topic, self.summary, (), CASE_DATE)


class ReviewerCaseSet(BaseModel):
    cases: list[ReviewerCase]

    @classmethod
    def load(cls, path: Path) -> "ReviewerCaseSet":
        return cls.model_validate_json(path.read_text(encoding="utf-8"))


@dataclass(frozen=True)
class ReviewerRun:
    case: ReviewerCase
    passed_review: bool | None
    """None when the reviewer gave no verdict."""
    supported_share: float | None
    unsupported_claims: tuple[str, ...]

    @property
    def is_right(self) -> bool:
        return self.passed_review is self.case.should_pass


def run_reviewer_case(
    case: ReviewerCase, reviewer: SourceReviewer, min_supported_share: float
) -> ReviewerRun:
    try:
        verdict = reviewer.review(case.discovery(), case.sources)
    except ReviewUnavailableError:
        return ReviewerRun(case, None, None, ())
    return ReviewerRun(
        case,
        verdict.approves(min_supported_share),
        verdict.supported_share,
        verdict.unsupported_claims,
    )


# Approval limits compared in the report, like the similarity limits of the RAG eval.
SWEPT_SHARES = (0.5, 0.6, 0.67, 0.75, 0.9, 1.0)


@dataclass(frozen=True)
class ThresholdOutcome:
    min_supported_share: float
    invented_caught: int
    invented_total: int
    faithful_rejected: int
    faithful_total: int


def sweep_thresholds(runs: list[ReviewerRun]) -> list[ThresholdOutcome]:
    """What each approval limit would have decided, from the shares the reviewer gave.

    Runs without a verdict are left out: no limit changes them.
    """
    judged = [run for run in runs if run.supported_share is not None]
    invented = [run for run in judged if not run.case.should_pass]
    faithful = [run for run in judged if run.case.should_pass]
    return [
        ThresholdOutcome(
            share,
            invented_caught=sum(_share_of(run) < share for run in invented),
            invented_total=len(invented),
            faithful_rejected=sum(_share_of(run) < share for run in faithful),
            faithful_total=len(faithful),
        )
        for share in SWEPT_SHARES
    ]


def _share_of(run: ReviewerRun) -> float:
    return run.supported_share if run.supported_share is not None else 0.0


@dataclass(frozen=True)
class ReviewerSummary:
    invented_caught: int
    invented_total: int
    faithful_rejected: int
    faithful_total: int
    no_verdict: int

    @classmethod
    def of(cls, runs: list[ReviewerRun]) -> "ReviewerSummary":
        invented = [run for run in runs if not run.case.should_pass]
        faithful = [run for run in runs if run.case.should_pass]
        return cls(
            invented_caught=sum(run.passed_review is False for run in invented),
            invented_total=len(invented),
            faithful_rejected=sum(run.passed_review is False for run in faithful),
            faithful_total=len(faithful),
            no_verdict=sum(run.passed_review is None for run in runs),
        )
