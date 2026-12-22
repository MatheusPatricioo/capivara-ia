"""The living profile of one agent, in layers that change at different speeds.

- core: who the agent is (name, species, role, traits, limits, permissions); fixed.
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
    """Short intentions, not fixed orders: revised at every new event."""

    intentions: tuple[str, ...]
    reason: str
    made_at: SimTime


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
