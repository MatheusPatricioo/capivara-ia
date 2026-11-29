import logging

from opentelemetry import trace
from opentelemetry.trace import Tracer

from src.application import tracing
from src.domain.discovery import Discovery
from src.domain.review import ReviewUnavailableError, ReviewVerdict, SourceReviewer

logger = logging.getLogger(__name__)

REVIEWER_AGENT_NAME = "revisora"
SHOWN_UNSUPPORTED_CLAIMS = 3


class DiscoveryRejectedError(Exception):
    """The reviewer did not approve the discovery. The message goes back to the researcher:
    what to fix, or, after the last round, to not save it this time."""


class ReviewGate:
    """Stands between the researcher and her discoveries folder, for one conversation.

    Each discovery is checked by the source reviewer. A rejection goes back to the
    researcher with the claims that had no source, so she can rewrite and try again, up to
    max_rounds rejections; after that she is told to not save it this time.

    When the reviewer itself fails (model offline, answer out of shape), the discovery is
    let through and the failure logged: the sources were already checked by URL, and a
    broken reviewer should not stop her life.
    """

    def __init__(
        self,
        reviewer: SourceReviewer,
        min_supported_share: float,
        max_rounds: int,
        tracer: Tracer | None = None,
    ) -> None:
        self._reviewer = reviewer
        self._min_supported_share = min_supported_share
        self._max_rounds = max_rounds
        self._tracer = tracer or trace.get_tracer(__name__)
        self._rejections = 0

    def check(self, discovery: Discovery, evidence: str) -> None:
        """Returns when the discovery may be saved; raises DiscoveryRejectedError otherwise."""
        if self._rejections >= self._max_rounds:
            raise DiscoveryRejectedError(_GIVE_UP_MESSAGE)
        with self._tracer.start_as_current_span("source_review") as span:
            span.set_attribute(tracing.OBSERVATION_TYPE, tracing.AGENT)
            span.set_attribute(tracing.AGENT_NAME, REVIEWER_AGENT_NAME)
            tracing.record_input(span, {"discovery": discovery.summary, "evidence": evidence})
            verdict = self._verdict_or_none(discovery, evidence)
            if verdict is None:
                tracing.record_output(span, "reviewer unavailable: let through")
                return
            tracing.record_output(span, _describe(verdict))
            if verdict.approves(self._min_supported_share):
                logger.info("Source review approved '%s'", discovery.title)
                return
            self._rejections += 1
            logger.info(
                "Source review rejected '%s' (round %d): %s",
                discovery.title,
                self._rejections,
                "; ".join(verdict.unsupported_claims),
            )
            raise DiscoveryRejectedError(self._rejection_message(verdict))

    @property
    def rejections(self) -> int:
        return self._rejections

    def _verdict_or_none(self, discovery: Discovery, evidence: str) -> ReviewVerdict | None:
        try:
            return self._reviewer.review(discovery, evidence)
        except ReviewUnavailableError as error:
            logger.warning("Source review skipped: %s", error)
            return None

    def _rejection_message(self, verdict: ReviewVerdict) -> str:
        claims = "; ".join(verdict.unsupported_claims[:SHOWN_UNSUPPORTED_CLAIMS])
        if self._rejections >= self._max_rounds:
            return f"the source reviewer found no source for: {claims}. {_GIVE_UP_MESSAGE}"
        return (
            f"the source reviewer found no source for: {claims}. Rewrite the summary with "
            "only what your search results say (leave those facts out) and save again"
        )


_GIVE_UP_MESSAGE = (
    "Do not save this discovery this time: tell what you found interesting without saving it"
)


def _describe(verdict: ReviewVerdict) -> str:
    return (
        f"{verdict.supported_claims}/{verdict.total_claims} claims with a source;"
        f" unsupported: {list(verdict.unsupported_claims)}"
    )
