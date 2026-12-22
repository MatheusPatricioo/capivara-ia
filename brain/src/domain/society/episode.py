"""Episodic memory: what one agent lived, heard or concluded, with its origin.

Retrieval scores each memory by relevance, recency and importance, the three signals of
Generative Agents, with equal weights. One memory store belongs to one agent: it refuses
an episode owned by another one, so no agent reads another's memory.
"""

from dataclasses import dataclass
from enum import StrEnum

from src.domain.evidence import normalized
from src.domain.society.sim_time import SimTime

RECENCY_HALF_LIFE_MINUTES = 6 * 60


class MemorySource(StrEnum):
    OWN_PERCEPTION = "percepcao propria"
    HEARD_FROM = "ouvi de"
    REFLECTION = "reflexao"
    CONSOLIDATION = "consolidacao"
    CREATOR = "criador"


@dataclass(frozen=True)
class Episode:
    episode_id: str
    owner: str
    summary: str
    participants: tuple[str, ...]
    place: str
    at: SimTime
    importance: float
    emotion: str
    source: MemorySource
    confidence: float
    source_agent: str = ""
    """Who said it, for HEARD_FROM."""
    links: tuple[str, ...] = ()
    """Event ids, audit steps or the episodes a reflection came from."""

    @property
    def is_hypothesis(self) -> bool:
        return self.source is MemorySource.REFLECTION


@dataclass(frozen=True)
class Recalled:
    episode: Episode
    score: float


class ForeignMemoryError(ValueError):
    """An episode of one agent offered to another agent's memory."""


class EpisodicMemory:
    def __init__(self, owner: str) -> None:
        self.owner = owner
        self._episodes: list[Episode] = []

    def remember(self, episode: Episode) -> None:
        if episode.owner != self.owner:
            raise ForeignMemoryError(f"{episode.owner}'s memory cannot go to {self.owner}")
        self._episodes.append(episode)

    def all(self) -> list[Episode]:
        return list(self._episodes)

    def since(self, moment: SimTime) -> list[Episode]:
        return [episode for episode in self._episodes if episode.at >= moment]

    def recall(self, cue: str, now: SimTime, limit: int = 5) -> list[Recalled]:
        """The memories that best fit the cue, most useful first."""
        scored = [Recalled(e, _score(e, cue, now)) for e in self._episodes]
        return sorted(scored, key=lambda recalled: -recalled.score)[:limit]


def _score(episode: Episode, cue: str, now: SimTime) -> float:
    return _relevance(episode.summary, cue) + _recency(episode.at, now) + episode.importance


def _relevance(summary: str, cue: str) -> float:
    cue_words = set(normalized(cue).split())
    if not cue_words:
        return 0.0
    return len(cue_words & set(normalized(summary).split())) / len(cue_words)


def _recency(at: SimTime, now: SimTime) -> float:
    elapsed = max(0, now.minutes_since(at))
    return float(0.5 ** (elapsed / RECENCY_HALF_LIFE_MINUTES))
