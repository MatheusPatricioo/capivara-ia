"""The source review: before a discovery is saved, a second agent checks that each fact in
it comes from the pages she cited."""

from dataclasses import dataclass
from typing import Protocol

from src.domain.discovery import Discovery


class ReviewUnavailableError(Exception):
    """The reviewer could not give a verdict (model offline, answer out of shape)."""


@dataclass(frozen=True)
class ReviewVerdict:
    supported_claims: int
    unsupported_claims: tuple[str, ...]

    @property
    def total_claims(self) -> int:
        return self.supported_claims + len(self.unsupported_claims)

    @property
    def supported_share(self) -> float:
        """1.0 when every factual claim has a real quote (or there are no claims at all)."""
        if self.total_claims == 0:
            return 1.0
        return self.supported_claims / self.total_claims

    def approves(self, min_supported_share: float) -> bool:
        return self.supported_share >= min_supported_share


class SourceReviewer(Protocol):
    def review(self, discovery: Discovery, evidence: str) -> ReviewVerdict:
        """Raises ReviewUnavailableError when no verdict could be reached."""
        ...
