"""The living profile of one agent, in layers that change at different speeds.

- core: who the agent is (name, species, role, traits, fears, desires, limits,
  permissions, way of speaking, tendencies); fixed.
- beliefs: what it holds true, each with origin, confidence and evidence; a new belief
  supersedes an old one, never overwrites it.
- relations, goals, emotion: change with evidence, every change logged.
- plan: short intentions, revised at every new event.
"""

from dataclasses import dataclass, field, replace
from enum import StrEnum

from src.domain.society.sim_time import SimTime

SELF = "self"
"""Origin of what the agent concluded or lived itself."""


class Action(StrEnum):
    """What an agent may try in the garden. Permissions are a set of these."""

    MOVE = "move"
    SPEAK = "speak"
    OBSERVE = "observe"
    WAIT = "wait"
    CROSS = "cross"
    GUARD = "guard"
    OPEN_FENCE = "open_fence"
    CHANGE_RULE = "change_rule"
    RECALL_PAST = "recall_past"
    """A tool, not a step in the garden: ask the older brain what was lived about a cue."""


@dataclass(frozen=True)
class Bounds:
    """Limits from the sheet that the world's rules enforce, never the agent's wishes."""

    cross_needs_company: bool = False
    """Crosses the fence only with someone it trusts beside it."""
    home: str = ""
    max_minutes_away: int | None = None
    """Alone, away from home longer than this, it may only move back toward home."""
    active_hours: tuple[int, int] | None = None
    """(from hour, to hour); outside them it stays put at home. (18, 6) is the night."""
    sight_range: int = 1
    """How many places away it notices movement (1: its place and the neighbouring ones)."""
    retells_as_doubt: bool = False
    """What it passes on is heard as a doubt (a hypothesis), never as a fact."""

    def active_at(self, minute: int) -> bool:
        if self.active_hours is None:
            return True
        start, end = (hour * 60 for hour in self.active_hours)
        return start <= minute < end if start < end else minute >= start or minute < end


@dataclass(frozen=True)
class Reaction:
    """One entry of an agent's reaction vocabulary: a name, the world action it tries, at
    what, and in which situations. New ones come from data; the world still judges them."""

    name: str
    action: Action
    target: str
    """aqui, lugar_do_evento, longe, protegido, casa, comida or quem_esta_aqui."""
    when: tuple[str, ...]
    """Situations: ameaca, protegido_em_perigo, novidade, companhia, fora_do_limite, fome,
    cansaco, sem_novidade or sempre."""
    priority: int
    """Lower goes first when several fit."""


@dataclass(frozen=True)
class AgentCore:
    """The fixed layer: reflection or wishes never add a permission here."""

    agent_id: str
    name: str
    species: str
    role: str
    traits: tuple[str, ...]
    limits: tuple[str, ...]
    permissions: frozenset[Action]
    credulity: float
    """How much of what others say it takes in (0 to 1): the cub is easily influenced."""
    fears: tuple[str, ...] = ()
    desires: tuple[str, ...] = ()
    speech_style: str = ""
    """How it talks, in a few words, for whoever writes its lines."""
    tendencies: tuple[str, ...] = ()
    """What it tends to do ("segue a mae", "foge do predador"), for the planner."""
    bounds: Bounds = field(default_factory=Bounds)
    reactions: tuple[Reaction, ...] = ()
    """Its reaction vocabulary, only with actions it is permitted."""


@dataclass(frozen=True)
class Belief:
    belief_id: str
    statement: str
    origin: str
    """Who it came from: SELF, another agent's id, or "creator"."""
    confidence: float
    since: SimTime
    evidence_for: tuple[str, ...] = ()
    evidence_against: tuple[str, ...] = ()
    is_hypothesis: bool = False
    superseded_by: str | None = None
    supersede_reason: str = ""

    @property
    def is_current(self) -> bool:
        return self.superseded_by is None


@dataclass(frozen=True)
class Relation:
    """How the agent sees another one, each feeling from 0 to 1."""

    trusts: float = 0.5
    fears: float = 0.0
    protects: float = 0.0
    influences: float = 0.0


@dataclass(frozen=True)
class Goal:
    text: str
    why: str


@dataclass(frozen=True)
class EmotionalState:
    """Simulated drives and feelings, each from 0 to 1."""

    fear: float = 0.1
    curiosity: float = 0.5
    hunger: float = 0.2
    tiredness: float = 0.2


@dataclass(frozen=True)
class Plan:
    """In layers, revised at every new event: the intent for this part of the day, the steps
    toward it (intentions) and, first among them, what it does now."""

    intentions: tuple[str, ...]
    reason: str
    made_at: SimTime
    period: str = ""
    reaction: str = ""
    """The reaction that shaped the steps, when one did."""


@dataclass(frozen=True)
class ProfileChange:
    """One logged change: what layer, from what, to what, when and why."""

    at: SimTime
    layer: str
    before: str
    after: str
    reason: str


def clamp(value: float) -> float:
    return max(0.0, min(1.0, value))


@dataclass
class AgentProfile:
    core: AgentCore
    goals: tuple[Goal, ...]
    emotion: EmotionalState = field(default_factory=EmotionalState)
    relations: dict[str, Relation] = field(default_factory=dict)
    beliefs: list[Belief] = field(default_factory=list)
    reflections: list[str] = field(default_factory=list)
    """Ids of the reflection episodes, the hypotheses it drew from its memories."""
    plan: Plan | None = None
    changes: list[ProfileChange] = field(default_factory=list)

    @property
    def agent_id(self) -> str:
        return self.core.agent_id

    def may(self, action: Action) -> bool:
        return action in self.core.permissions

    def current_beliefs(self) -> list[Belief]:
        return [belief for belief in self.beliefs if belief.is_current]

    def relation_to(self, other_id: str) -> Relation:
        return self.relations.get(other_id, Relation())

    def hold(self, belief: Belief, at: SimTime) -> None:
        """Adds a belief, or supersedes the current one with the same statement."""
        old = next((b for b in self.current_beliefs() if b.statement == belief.statement), None)
        if old is not None:
            reason = f"nova evidencia de {belief.origin}"
            self.beliefs[self.beliefs.index(old)] = replace(
                old, superseded_by=belief.belief_id, supersede_reason=reason
            )
        self.beliefs.append(belief)
        before = f"{old.confidence:.2f} ({old.origin})" if old else "-"
        self._log(
            at,
            "belief",
            before,
            f"{belief.statement}: {belief.confidence:.2f} ({belief.origin})",
            "crenca nova" if old is None else "substitui a anterior",
        )

    def feel(self, emotion: EmotionalState, at: SimTime, reason: str) -> None:
        if emotion != self.emotion:
            self._log(at, "emotion", _emotion_text(self.emotion), _emotion_text(emotion), reason)
            self.emotion = emotion

    def relate(self, other_id: str, relation: Relation, at: SimTime, reason: str) -> None:
        old = self.relation_to(other_id)
        if relation != old:
            self._log(
                at, f"relation:{other_id}", _relation_text(old), _relation_text(relation), reason
            )
            self.relations[other_id] = relation

    def revise_plan(self, plan: Plan) -> None:
        before = " | ".join(self.plan.intentions) if self.plan else "-"
        after = " | ".join(plan.intentions)
        if before != after:
            self._log(plan.made_at, "plan", before, after, plan.reason)
        self.plan = plan

    def _log(self, at: SimTime, layer: str, before: str, after: str, reason: str) -> None:
        self.changes.append(ProfileChange(at, layer, before, after, reason))


def _emotion_text(emotion: EmotionalState) -> str:
    return (
        f"medo {emotion.fear:.2f}, curiosidade {emotion.curiosity:.2f}, "
        f"fome {emotion.hunger:.2f}, cansaco {emotion.tiredness:.2f}"
    )


def _relation_text(relation: Relation) -> str:
    return (
        f"confia {relation.trusts:.2f}, teme {relation.fears:.2f}, "
        f"protege {relation.protects:.2f}, influencia {relation.influences:.2f}"
    )
