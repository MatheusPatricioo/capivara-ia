import random

import pytest

from src.application.society.social_loop import SocialLoop, Society
from src.domain.society.audit import Stage
from src.domain.society.episode import EpisodicMemory, Recalled
from src.domain.society.garden_map import FENCE, FOREST, GARDEN, PASSAGE
from src.domain.society.profile import Action, AgentCore, AgentProfile, Plan
from src.domain.society.sim_time import SimTime
from src.domain.society.world_event import EventKind, WorldEvent
from src.domain.society.world_rules import Attempt, WorldState
from src.infrastructure.society_audit_trail import InMemoryAuditTrail

NIGHT = SimTime(1, 19 * 60)
PREDATOR = WorldEvent("e1", EventKind.PREDATOR_APPEARED, "predador", PASSAGE, NIGHT, "o predador")


class WaitingPlanner:
    def plan(
        self,
        profile: AgentProfile,
        recalled: list[Recalled],
        memory: EpisodicMemory,
        state: WorldState,
        now: SimTime,
    ) -> Plan:
        return Plan(("esperar",), "teste", now)

    def next_attempt(self, profile: AgentProfile, state: WorldState) -> Attempt | None:
        return Attempt(profile.agent_id, Action.WAIT)


def agent(agent_id: str) -> AgentProfile:
    core = AgentCore(agent_id, agent_id, "capivara", "teste", (), (), frozenset(Action), 0.5)
    return AgentProfile(core, goals=())


@pytest.fixture
def trail() -> InMemoryAuditTrail:
    return InMemoryAuditTrail()


@pytest.fixture
def loop(trail: InMemoryAuditTrail) -> SocialLoop:
    positions = {"mae": FENCE, "filhote": GARDEN, "predador": FOREST}
    society = Society.of([agent(a) for a in positions], WorldState(positions))
    return SocialLoop(society, WaitingPlanner(), trail, random.Random(1))


def test_only_agents_in_sight_remember_the_event(loop: SocialLoop) -> None:
    loop.handle(PREDATOR)

    remembered = {a: len(m.all()) for a, m in loop.society.memories.items()}
    assert remembered == {"mae": 1, "filhote": 0, "predador": 1}


def test_a_perceiver_goes_through_every_step_of_the_loop_in_order(
    loop: SocialLoop, trail: InMemoryAuditTrail
) -> None:
    loop.handle(PREDATOR)

    mother = [e.stage for e in trail.entries if e.agent == "mae"]
    assert mother == [
        Stage.PERCEPTION,
        Stage.EMOTION,
        Stage.RECALL,
        Stage.PLAN,
        Stage.ACTION,
        Stage.VERDICT,
        Stage.RESULT,
    ]


def test_the_world_event_changes_the_world_state(loop: SocialLoop) -> None:
    loop.handle(PREDATOR)

    assert (loop.society.state.predator_guarding, loop.society.state.positions["predador"]) == (
        True,
        PASSAGE,
    )
