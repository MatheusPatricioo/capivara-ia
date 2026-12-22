"""What the social loop needs from outside, so the rules-based parts can later be swapped
for a language model without touching the loop."""

from typing import Protocol

from src.domain.society.audit import AuditEntry
from src.domain.society.episode import EpisodicMemory, Recalled
from src.domain.society.profile import AgentProfile, Plan
from src.domain.society.sim_time import SimTime
from src.domain.society.world_rules import Attempt, WorldState


class AuditTrail(Protocol):
    def record(self, entry: AuditEntry) -> None: ...


class Reflector(Protocol):
    def should_reflect(self, profile: AgentProfile, recalled: list[Recalled]) -> bool: ...

    def hypothesis(self, profile: AgentProfile, recalled: list[Recalled]) -> str | None:
        """A higher-level conclusion from the memories, always a hypothesis, or None."""
        ...


class Planner(Protocol):
    def plan(
        self,
        profile: AgentProfile,
        recalled: list[Recalled],
        memory: EpisodicMemory,
        state: WorldState,
        now: SimTime,
    ) -> Plan:
        """memory is the agent's own, never another's."""
        ...

    def next_attempt(self, profile: AgentProfile, state: WorldState) -> Attempt | None: ...
