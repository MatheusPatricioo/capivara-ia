from datetime import date

import pytest

from src.application.review_gate import DiscoveryRejectedError, ReviewGate
from src.domain.discovery import Discovery
from tests.fakes.source_reviewers import (
    APPROVING,
    REJECTING,
    BrokenSourceReviewer,
    CannedSourceReviewer,
)

MIN_SUPPORTED_SHARE = 0.75
MAX_ROUNDS = 2
EVIDENCE = "Fireflies\nhttps://example.com/f\nLight comes from a chemical reaction."
DISCOVERY = Discovery(
    title="Vaga-lumes",
    topic="insetos",
    summary="A luz vem de uma reação química. Eles vivem dez anos.",
    sources=("https://example.com/f",),
    discovered_on=date(2026, 11, 24),
)


def gate_with(reviewer: CannedSourceReviewer | BrokenSourceReviewer) -> ReviewGate:
    return ReviewGate(reviewer, MIN_SUPPORTED_SHARE, MAX_ROUNDS)


@pytest.fixture
def rejecting_gate() -> ReviewGate:
    return gate_with(CannedSourceReviewer(REJECTING))


def test_lets_an_approved_discovery_through() -> None:
    gate_with(CannedSourceReviewer(APPROVING)).check(DISCOVERY, EVIDENCE)


def test_shows_the_reviewer_the_evidence() -> None:
    reviewer = CannedSourceReviewer(APPROVING)

    gate_with(reviewer).check(DISCOVERY, EVIDENCE)

    assert reviewer.reviewed == [(DISCOVERY, EVIDENCE)]


def test_a_rejection_names_the_facts_without_a_source(rejecting_gate: ReviewGate) -> None:
    with pytest.raises(DiscoveryRejectedError, match="vivem dez anos"):
        rejecting_gate.check(DISCOVERY, EVIDENCE)


def test_a_first_rejection_asks_her_to_rewrite_and_save_again(rejecting_gate: ReviewGate) -> None:
    with pytest.raises(DiscoveryRejectedError, match="save again"):
        rejecting_gate.check(DISCOVERY, EVIDENCE)


def test_the_last_rejection_tells_her_to_not_save_this_time(rejecting_gate: ReviewGate) -> None:
    with pytest.raises(DiscoveryRejectedError):
        rejecting_gate.check(DISCOVERY, EVIDENCE)

    with pytest.raises(DiscoveryRejectedError, match="Do not save this discovery"):
        rejecting_gate.check(DISCOVERY, EVIDENCE)


def test_after_the_last_round_it_does_not_ask_the_reviewer_again() -> None:
    reviewer = CannedSourceReviewer(REJECTING)
    gate = gate_with(reviewer)
    for _ in range(MAX_ROUNDS):
        with pytest.raises(DiscoveryRejectedError):
            gate.check(DISCOVERY, EVIDENCE)

    with pytest.raises(DiscoveryRejectedError):
        gate.check(DISCOVERY, EVIDENCE)

    assert len(reviewer.reviewed) == MAX_ROUNDS


def test_counts_the_rejections(rejecting_gate: ReviewGate) -> None:
    with pytest.raises(DiscoveryRejectedError):
        rejecting_gate.check(DISCOVERY, EVIDENCE)

    assert rejecting_gate.rejections == 1


def test_a_broken_reviewer_lets_the_discovery_through() -> None:
    gate_with(BrokenSourceReviewer()).check(DISCOVERY, EVIDENCE)


def test_a_broken_reviewer_is_logged(caplog: pytest.LogCaptureFixture) -> None:
    gate_with(BrokenSourceReviewer()).check(DISCOVERY, EVIDENCE)

    assert "Source review skipped: model offline" in caplog.text
