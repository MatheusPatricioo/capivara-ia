"""Interviews, as in the Stanford generative agents study: each animal answers questions
about what it lived, only from its own sheet, memories, beliefs, relations, feelings and
plan. Nobody reads another's mind, and every answer names what it rests on (memory and
belief ids), so a reader can check it against the audit log.

The answers are plain rules over that state, with no language model: the same society
gives the same answers.
"""

from collections.abc import Mapping
from dataclasses import dataclass

from src.domain.society.episode import Episode, EpisodicMemory, MemoryKind, MemorySource
from src.domain.society.profile import SELF, AgentProfile, Belief
from src.domain.society.sim_time import SimTime

LIVED_LIMIT = 3
BELIEF_LIMIT = 3
RECALL_LIMIT = 3


@dataclass(frozen=True)
class Question:
    key: str
    text: str


WHO = Question("quem_e", "Quem e voce?")
LIVED = Question("o_que_viveu", "O que de mais importante aconteceu com voce?")
TRUST = Question("em_quem_confia", "Em quem voce mais confia, e de quem tem medo?")
BELIEFS = Question("no_que_acredita", "No que voce acredita agora?")
FEELING = Question("como_se_sente", "Como voce esta se sentindo?")
PLAN = Question("o_que_pretende", "O que voce pretende fazer, e por que?")
QUESTIONS = (WHO, LIVED, TRUST, BELIEFS, FEELING, PLAN)


@dataclass(frozen=True)
class Answer:
    question: Question
    text: str
    sources: tuple[str, ...] = ()
    """Ids of the memories and beliefs the answer rests on."""


@dataclass(frozen=True)
class Interview:
    agent_id: str
    name: str
    at: SimTime
    answers: tuple[Answer, ...]

    def as_record(self) -> dict[str, object]:
        return {
            "agent": self.agent_id,
            "name": self.name,
            "day": self.at.day,
            "minute": self.at.minute,
            "answers": [
                {"question": a.question.key, "text": a.text, "sources": list(a.sources)}
                for a in self.answers
            ],
        }


def interview(
    profile: AgentProfile,
    memory: EpisodicMemory,
    names: Mapping[str, str],
    now: SimTime,
    extra: tuple[str, ...] = (),
) -> Interview:
    """The standard questions, then each extra one (answered from what it recalls)."""
    answers = [
        _who(profile),
        _lived(memory, names),
        _trust(profile, names),
        _beliefs(profile, names),
        _feeling(profile),
        _plan(profile),
        *(ask(memory, question, names, now) for question in extra),
    ]
    return Interview(profile.agent_id, profile.core.name, now, tuple(answers))


def ask(memory: EpisodicMemory, question: str, names: Mapping[str, str], now: SimTime) -> Answer:
    """A free question: the memories that best match its words, as the agent recalls them."""
    recalled = [r for r in memory.recall(question, now, RECALL_LIMIT) if r.relevance > 0]
    asked = Question("livre", question)
    if not recalled:
        return Answer(asked, "Nao lembro de nada sobre isso.")
    lines = [_told(r.episode, names) for r in recalled]
    return Answer(
        asked, "Lembro que " + "; ".join(lines) + ".", tuple(r.episode.episode_id for r in recalled)
    )


def _who(profile: AgentProfile) -> Answer:
    core = profile.core
    traits = ", ".join(core.traits[:3])
    text = f"Sou {core.name}, {core.species}, {core.role}"
    return Answer(WHO, f"{text}. Sou {traits}." if traits else f"{text}.")


def _lived(memory: EpisodicMemory, names: Mapping[str, str]) -> Answer:
    lived = [
        e
        for e in memory.all()
        if e.kind is not MemoryKind.PLAN and e.source is not MemorySource.INITIAL
    ]
    top = sorted(lived, key=lambda e: (-e.importance, e.at.day, e.at.minute))[:LIVED_LIMIT]
    if not top:
        return Answer(LIVED, "Ainda nao aconteceu nada que eu lembre.")
    top.sort(key=lambda e: (e.at.day, e.at.minute))
    lines = [f"{e.at.label()}: {_told(e, names)}" for e in top]
    return Answer(LIVED, "; ".join(lines) + ".", tuple(e.episode_id for e in top))


def _trust(profile: AgentProfile, names: Mapping[str, str]) -> Answer:
    others = {other: rel for other, rel in profile.relations.items() if other != profile.agent_id}
    if not others:
        return Answer(TRUST, "Ainda nao conheco ninguem aqui.")
    trusted = max(sorted(others), key=lambda other: others[other].trusts)
    feared = max(sorted(others), key=lambda other: others[other].fears)
    text = f"Confio mais em {names.get(trusted, trusted)} ({others[trusted].trusts:.2f})"
    if others[feared].fears > 0:
        text += f" e tenho medo de {names.get(feared, feared)} ({others[feared].fears:.2f})"
    else:
        text += " e nao tenho medo de ninguem"
    return Answer(TRUST, text + ".")


def _beliefs(profile: AgentProfile, names: Mapping[str, str]) -> Answer:
    current = sorted(profile.current_beliefs(), key=lambda b: (-b.confidence, b.belief_id))[
        :BELIEF_LIMIT
    ]
    if not current:
        return Answer(BELIEFS, "Nao tenho certeza de nada ainda.")
    lines = [f"{b.statement} ({b.confidence:.2f}, {_origin(b, names)})" for b in current]
    return Answer(BELIEFS, "; ".join(lines) + ".", tuple(b.belief_id for b in current))


def _feeling(profile: AgentProfile) -> Answer:
    emotion = profile.emotion
    levels = {
        "medo": emotion.fear,
        "curiosidade": emotion.curiosity,
        "fome": emotion.hunger,
        "cansaco": emotion.tiredness,
    }
    strongest = max(levels, key=lambda name: levels[name])
    numbers = ", ".join(f"{name} {value:.2f}" for name, value in levels.items())
    return Answer(FEELING, f"O que mais sinto agora e {strongest} ({numbers}).")


def _plan(profile: AgentProfile) -> Answer:
    plan = profile.plan
    if plan is None or not plan.intentions:
        return Answer(PLAN, "Ainda nao decidi nada.")
    later = f" Depois: {'; '.join(plan.intentions[1:3])}." if len(plan.intentions) > 1 else ""
    return Answer(PLAN, f"Vou {plan.intentions[0]}.{later} O que pesou: {plan.reason}.")


def _origin(belief: Belief, names: Mapping[str, str]) -> str:
    if belief.origin == SELF:
        return "eu mesmo conclui" if belief.is_hypothesis else "eu vi"
    return f"ouvi de {names.get(belief.origin, belief.origin)}"


def _told(episode: Episode, names: Mapping[str, str]) -> str:
    if episode.source is MemorySource.HEARD_FROM and episode.source_agent:
        return (
            f"{names.get(episode.source_agent, episode.source_agent)} me contou: {episode.summary}"
        )
    return episode.summary
