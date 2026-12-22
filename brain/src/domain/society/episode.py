"""Episodic memory: what one agent lived, heard, said or concluded, with its origin.

Every memory carries its kind (observation, conversation, reflection, plan), where it came
from, how sure the agent is, when it happened, how important it was (0 to 1) and links to
what it rests on (event ids, or the memories a reflection came from).

Retrieval scores each memory by three signals, each already between 0 and 1, so their
weights (RecallWeights) read directly as how much each one counts:
- relevance: the share of the cue's words found in the memory;
- recency: halves every recency_half_life_minutes of simulated time since the memory
  was made;
- importance: as stored.
One memory store belongs to one agent: it refuses an episode owned by another one, so no
agent reads another's memory.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from src.domain.evidence import normalized
from src.domain.society.sim_time import SimTime


class MemorySource(StrEnum):
    OWN_PERCEPTION = "percepcao propria"
    HEARD_FROM = "ouvi de"
    REFLECTION = "reflexao"
    CONSOLIDATION = "consolidacao"
    CREATOR = "criador"
    INITIAL = "memoria inicial"
    """Given by the agent's sheet."""
    HISTORY = "historico do cerebro antigo"
    """Lived by the mother in the older brain (research, drawings, letters, diary)."""


class MemoryKind(StrEnum):
    OBSERVATION = "observacao"
    CONVERSATION = "conversa"
    """What the agent heard or said."""
    REFLECTION = "reflexao"
    PLAN = "plano"


@dataclass(frozen=True)
class RecallWeights:
    """How much each signal counts when an agent recalls. A profile may tune them."""

    relevance: float = 1.0
    recency: float = 1.0
    importance: float = 1.0
    recency_half_life_minutes: int = 6 * 60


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
    kind: MemoryKind = MemoryKind.OBSERVATION

    @property
    def is_hypothesis(self) -> bool:
        return self.source is MemorySource.REFLECTION


@dataclass(frozen=True)
class Recalled:
    episode: Episode
    score: float
    relevance: float = 0.0
    recency: float = 0.0
    importance: float = 0.0


class ForeignMemoryError(ValueError):
    """An episode of one agent offered to another agent's memory."""


class EpisodicMemory:
    def __init__(
        self,
        owner: str,
        weights: RecallWeights | None = None,
        episodes: Iterable[Episode] = (),
    ) -> None:
        self.owner = owner
        self.weights = weights or RecallWeights()
        self._episodes: list[Episode] = []
        for episode in episodes:
            self.remember(episode)

    def remember(self, episode: Episode) -> None:
        if episode.owner != self.owner:
            raise ForeignMemoryError(f"{episode.owner}'s memory cannot go to {self.owner}")
        self._episodes.append(episode)

    def all(self) -> list[Episode]:
        return list(self._episodes)

    def since(self, moment: SimTime) -> list[Episode]:
        return [episode for episode in self._episodes if episode.at >= moment]

    def recall(self, cue: str, now: SimTime, limit: int = 5) -> list[Recalled]:
        """The memories that best fit the cue, most useful first; ties keep the older first."""
        scored = [score(e, cue, now, self.weights) for e in self._episodes]
        return sorted(scored, key=lambda recalled: -recalled.score)[:limit]


def score(episode: Episode, cue: str, now: SimTime, weights: RecallWeights) -> Recalled:
    relevance = _relevance(episode.summary, cue)
    recency = _recency(episode.at, now, weights.recency_half_life_minutes)
    total = (
        weights.relevance * relevance
        + weights.recency * recency
        + weights.importance * episode.importance
    )
    return Recalled(episode, total, relevance, recency, episode.importance)


def _relevance(summary: str, cue: str) -> float:
    cue_words = set(normalized(cue).split())
    if not cue_words:
        return 0.0
    return len(cue_words & set(normalized(summary).split())) / len(cue_words)


def _recency(at: SimTime, now: SimTime, half_life_minutes: int) -> float:
    elapsed = max(0, now.minutes_since(at))
    return float(0.5 ** (elapsed / half_life_minutes))
