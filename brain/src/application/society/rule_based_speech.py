"""Speech by simple rules, from the speaker's own memory, relations and goal: what it says
comes from what it lived, heard or concluded, never from a list of ready lines. A language
model can take this place later through the same calls.

- tell: the most important thing it knows that it has not yet told this listener; what it
  heard keeps the first origin and the confidence it had, and a hypothesis is told as one.
- warn: warns someone it protects about the danger it just saw.
- plant: Eva plants her idea from what she saw, framed by how much she sways the one she
  aims at, leaving out the predator (the audit log shows the omission). Her words are never
  the same as the last time.
"""

from collections.abc import Mapping

from src.domain.society.conversation import SAID_PREFIX
from src.domain.society.episode import Episode, EpisodicMemory, MemoryKind, MemorySource
from src.domain.society.profile import Action, AgentProfile
from src.domain.society.world_rules import Attempt

WORTH_TELLING = 0.5
"""Importance from which a memory is worth telling someone."""
HIDDEN_BY_EVA = "predador"
OUTSIDE_IDEA = "as respostas estao la fora"
DANGER_IDEA = "tem perigo perto"
DOUBTFUL_CONFIDENCE = 0.5
STATEMENT_FROM = 0.5
"""How much Eva must influence a listener to state her idea instead of asking."""


def tell(speaker: AgentProfile, listener: str, name: str, memory: EpisodicMemory) -> Attempt | None:
    """The most important memory it has not told this listener yet, or None."""
    told = " ".join(e.summary for e in memory.all() if e.summary.startswith(SAID_PREFIX))
    for episode in sorted(_tellable(memory), key=lambda e: (-e.importance, e.episode_id)):
        attempt = _telling(speaker, listener, name, episode)
        if attempt.words not in told:
            return attempt
    return None


def warn(speaker: AgentProfile, listener: str, name: str, danger: str) -> Attempt:
    words = f"Cuidado, {name}! {_plain(danger).capitalize()}."
    return Attempt(speaker.agent_id, Action.SPEAK, listener, words, DANGER_IDEA)


def plant(
    speaker: AgentProfile, audience: Mapping[str, str], memory: EpisodicMemory
) -> Attempt | None:
    """Eva's idea, to whoever of the audience she influences most: a statement to someone
    she sways, a question to someone she does not, about something she saw (never the
    predator), reminding them if she spoke to them before. Never her last words again."""
    if not audience:
        return None
    aimed = max(audience, key=lambda a: (speaker.relation_to(a).influences, a))
    name = audience[aimed]
    said = [e.summary for e in memory.all() if e.summary.startswith(SAID_PREFIX)]
    seen = [e for e in reversed(memory.all()) if e.source is MemorySource.OWN_PERCEPTION]
    hidden = tuple(
        dict.fromkeys(_plain(e.summary) for e in seen if HIDDEN_BY_EVA in e.summary.lower())
    )
    about_others = [
        e
        for e in seen
        if HIDDEN_BY_EVA not in e.summary.lower() and name.lower() not in e.summary.lower()
    ]
    hints = [_plain(e.summary) for e in sorted(about_others, key=lambda e: -e.importance)]
    goal = speaker.goals[0].text if speaker.goals else OUTSIDE_IDEA
    claim = OUTSIDE_IDEA if OUTSIDE_IDEA in goal else goal
    sways = speaker.relation_to(aimed).influences >= STATEMENT_FROM
    idea = (
        "as respostas estao la fora."
        if sways
        else "voce nunca se perguntou o que tem depois da cerca?"
    )
    again = "como eu disse, " if any(f'"{name},' in s for s in said) else ""
    last = said[-1] if said else ""
    for hint in [*dict.fromkeys(hints), ""]:
        middle = f"{hint}, e " if hint else ""
        words = f"{name}, {again}{middle}{idea}"
        if words not in last:
            return Attempt(speaker.agent_id, Action.SPEAK, aimed, words, claim, omitted=hidden)
    return None


def _tellable(memory: EpisodicMemory) -> list[Episode]:
    return [
        e
        for e in memory.all()
        if e.importance >= WORTH_TELLING
        and not e.summary.startswith(SAID_PREFIX)
        and e.source is not MemorySource.HISTORY
        and e.kind is not MemoryKind.PLAN
    ]


def _telling(speaker: AgentProfile, listener: str, name: str, episode: Episode) -> Attempt:
    me, doubt = speaker.agent_id, speaker.core.bounds.retells_as_doubt
    if episode.source is MemorySource.HEARD_FROM:
        belief = next((b for b in speaker.beliefs if episode.episode_id in b.evidence_for), None)
        opening = "acho que ouvi isso" if doubt else "ouvi isso"
        return Attempt(
            me,
            Action.SPEAK,
            listener,
            f"{name}, {opening}: {episode.summary}",
            belief.statement if belief else "",
            belief.origin if belief else episode.source_agent,
            belief.confidence if belief else episode.confidence,
            as_doubt=doubt,
        )
    if episode.source is MemorySource.REFLECTION:
        return Attempt(
            me,
            Action.SPEAK,
            listener,
            f"{name}, estou pensando: {episode.summary}",
            episode.summary,
            confidence=episode.confidence,
            as_doubt=True,
        )
    return Attempt(
        me,
        Action.SPEAK,
        listener,
        f"{name}, eu vi: {_plain(episode.summary)}.",
        _plain(episode.summary),
        confidence=DOUBTFUL_CONFIDENCE if doubt else 1.0,
        as_doubt=doubt,
    )


def _plain(summary: str) -> str:
    """A memory as something to say: without "vi: " or "eu: " and the final period."""
    return summary.removeprefix("vi: ").removeprefix("eu: ").rstrip(".")
