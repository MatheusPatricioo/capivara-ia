"""What the social loop needs from outside, so the rules-based parts can later be swapped
for a language model without touching the loop."""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol

from src.application.society.snapshot import SocietySnapshot
from src.domain.society.audit import AuditEntry
from src.domain.society.episode import EpisodicMemory, Recalled
from src.domain.society.past_life import PastFinding
from src.domain.society.profile import AgentProfile, Plan
from src.domain.society.sim_time import SimTime
from src.domain.society.spatial import SpatialMemory
from src.domain.society.world_event import WorldEvent
from src.domain.society.world_rules import Attempt, Verdict, WorldState


class AuditTrail(Protocol):
    def record(self, entry: AuditEntry) -> None: ...


class Reflector(Protocol):
    def should_reflect(self, profile: AgentProfile, recalled: list[Recalled]) -> bool: ...

    def hypothesis(self, profile: AgentProfile, recalled: list[Recalled]) -> str | None:
        """A higher-level conclusion from the memories, always a hypothesis, or None."""
        ...


@dataclass(frozen=True)
class Moment:
    """What one agent has to plan with: its own memory and spatial memory, never
    another's; of the others it knows only their names."""

    profile: AgentProfile
    recalled: list[Recalled]
    memory: EpisodicMemory
    state: WorldState
    now: SimTime
    spatial: SpatialMemory
    event: WorldEvent
    names: Mapping[str, str]


class Chooser(Protocol):
    """Picks one of the steps an animal can carry out now, by who it is; the rules built
    every option and still judge the one picked."""

    def choose(self, moment: Moment, options: list[str]) -> int:
        """The index of the option picked."""
        ...


class Planner(Protocol):
    def plan(self, moment: Moment) -> Plan: ...

    def next_attempt(self, profile: AgentProfile, state: WorldState) -> Attempt | None: ...


class SocietyStore(Protocol):
    """Where the society's state lives between runs (one world_id per world)."""

    def load(self, world_id: str) -> SocietySnapshot | None:
        """None for a world that was never saved."""
        ...

    def save(self, world_id: str, snapshot: SocietySnapshot) -> None: ...


class Body(Protocol):
    """The world that shows what the rules decided: it carries out an allowed action and
    shows a blocked one as blocked. It never decides anything."""

    def perform(self, attempt: Attempt, verdict: Verdict, at: SimTime) -> None: ...


class PastLife(Protocol):
    """What the older brain lived, for an agent allowed to recall_past. It only reads:
    nothing found here is ever written back to the older brain."""

    def recall(self, cue: str, limit: int) -> list[PastFinding]:
        """What matches the cue, the best first, each with its sources."""
        ...
