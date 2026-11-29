from src.domain.discovery import Discovery
from src.domain.review import ReviewUnavailableError, ReviewVerdict

APPROVING = ReviewVerdict(supported_claims=2, unsupported_claims=())
REJECTING = ReviewVerdict(supported_claims=0, unsupported_claims=("vivem dez anos",))


class CannedSourceReviewer:
    """Gives the same verdict every time and remembers what it was shown."""

    def __init__(self, verdict: ReviewVerdict) -> None:
        self._verdict = verdict
        self.reviewed: list[tuple[Discovery, str]] = []

    def review(self, discovery: Discovery, evidence: str) -> ReviewVerdict:
        self.reviewed.append((discovery, evidence))
        return self._verdict


class BrokenSourceReviewer:
    def review(self, discovery: Discovery, evidence: str) -> ReviewVerdict:
        raise ReviewUnavailableError("model offline")
