"""What one agent says becomes, for each listener, a memory "ouvi de fulano" and a belief
with the speaker as origin. Never a fact: its confidence depends on how much the listener
trusts the speaker and how easily it takes in what others say. A rumour keeps the first
origin; an agent may leave things out when it retells, and the audit log shows what.
"""

from dataclasses import dataclass

from src.domain.society.episode import Episode, MemorySource
from src.domain.society.profile import AgentProfile, Belief
from src.domain.society.sim_time import SimTime

SPEECH_IMPORTANCE = 0.6
SAID_PREFIX = "eu disse: "
"""How the speaker's own memory of what it said begins."""


@dataclass(frozen=True)
class Utterance:
    speaker: str
    words: str
    claim: str = ""
    """The idea the words carry, held as a belief by whoever hears them."""
    first_origin: str = ""
    """For a rumour: who said it first. Empty means the speaker."""

    @property
    def origin(self) -> str:
        return self.first_origin or self.speaker


@dataclass(frozen=True)
class Heard:
    episode: Episode
    belief: Belief | None


def heard_confidence(listener: AgentProfile, speaker: str) -> float:
    return round(listener.core.credulity * listener.relation_to(speaker).trusts, 2)


def hear(
    listener: AgentProfile, utterance: Utterance, place: str, at: SimTime, ids: tuple[str, str]
) -> Heard:
    """ids: the new episode's id and the new belief's id."""
    episode_id, belief_id = ids
    confidence = heard_confidence(listener, utterance.speaker)
    rumour = f" (contando o que {utterance.origin} disse)" if utterance.first_origin else ""
    episode = Episode(
        episode_id=episode_id,
        owner=listener.agent_id,
        summary=f'{utterance.speaker} me disse: "{utterance.words}"{rumour}',
        participants=(listener.agent_id, utterance.speaker),
        place=place,
        at=at,
        importance=SPEECH_IMPORTANCE,
        emotion="atencao",
        source=MemorySource.HEARD_FROM,
        confidence=confidence,
        source_agent=utterance.speaker,
    )
    belief = None
    if utterance.claim:
        belief = Belief(
            belief_id, utterance.claim, utterance.origin, confidence, at, evidence_for=(episode_id,)
        )
    return Heard(episode, belief)


@dataclass(frozen=True)
class Retelling:
    told: Utterance
    omitted: tuple[str, ...]


def retell(teller: str, original: Utterance, omit: tuple[str, ...]) -> Retelling:
    """The words passed on, minus the parts the teller leaves out."""
    words = original.words
    for part in omit:
        words = words.replace(part, "").strip(" ,.;")
    told = Utterance(teller, words, original.claim, first_origin=original.origin)
    return Retelling(told, tuple(part for part in omit if part in original.words))
