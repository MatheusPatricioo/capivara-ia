"""The limits in a sheet, held by the world's rules: crossing only in company, a time limit
away from home, resting outside active hours and a longer sight for movement. A limit
never becomes a permission, and a wish never lifts a limit."""

from dataclasses import replace

import pytest

from src.application.society.garden_scene import build_loop
from src.domain.society.audit import Stage
from src.domain.society.garden_map import (
    FENCE,
    GARDEN,
    HIGH_BRANCH,
    IN_THE_LAKE,
    LAKE_SHORE,
    PASSAGE,
    SHELTER,
)
from src.domain.society.perception import perceivers
from src.domain.society.profile import Action, AgentCore, AgentProfile, Bounds, Relation
from src.domain.society.sim_time import SimTime
from src.domain.society.world_event import EventKind, WorldEvent
from src.domain.society.world_rules import Attempt, WorldState, judge
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_sheets import read_sheets

NOON = SimTime(1, 12 * 60)
MIDNIGHT_ISH = SimTime(1, 23 * 60)
EVERYTHING = frozenset({Action.MOVE, Action.SPEAK, Action.OBSERVE, Action.WAIT, Action.CROSS})


def animal(
    agent_id: str, bounds: Bounds, relations: dict[str, Relation] | None = None
) -> AgentProfile:
    core = AgentCore(
        agent_id, agent_id.capitalize(), "teste", "teste", (), (), EVERYTHING, 0.5, bounds=bounds
    )
    return AgentProfile(core, goals=(), relations=relations or {})


@pytest.fixture
def duck() -> AgentProfile:
    return animal("antonio", Bounds(cross_needs_company=True), {"mae": Relation(trusts=0.7)})


@pytest.fixture
def axolotl() -> AgentProfile:
    return animal("carlinhos", Bounds(home=IN_THE_LAKE, max_minutes_away=60))


@pytest.fixture
def owl() -> AgentProfile:
    return animal("peninha", Bounds(home=HIGH_BRANCH, active_hours=(18, 6)))


def test_who_crosses_only_in_company_is_stopped_alone_at_the_fence(duck: AgentProfile) -> None:
    alone = WorldState({"antonio": FENCE}, fence_open=True)

    verdict = judge(Attempt("antonio", Action.CROSS, PASSAGE), duck, alone, NOON)

    assert verdict.reason == "Antonio nao atravessa sozinho"


def test_someone_trusted_beside_it_counts_as_company(duck: AgentProfile) -> None:
    with_mother = WorldState({"antonio": FENCE, "mae": FENCE}, fence_open=True)

    assert judge(Attempt("antonio", Action.CROSS, PASSAGE), duck, with_mother, NOON).allowed


def test_someone_it_fears_is_no_company(duck: AgentProfile) -> None:
    feared = replace(duck, relations={"predador": Relation(trusts=0.6, fears=0.7)})
    with_predator = WorldState({"antonio": FENCE, "predador": FENCE}, fence_open=True)

    assert not judge(Attempt("antonio", Action.CROSS, PASSAGE), feared, with_predator, NOON).allowed


def test_away_from_home_past_the_limit_it_may_only_go_back(axolotl: AgentProfile) -> None:
    out = WorldState({"carlinhos": GARDEN}, last_home={"carlinhos": SimTime(1, 10 * 60)})

    further = judge(Attempt("carlinhos", Action.MOVE, FENCE), axolotl, out, NOON)
    back = judge(Attempt("carlinhos", Action.MOVE, LAKE_SHORE), axolotl, out, NOON)

    assert (further.reason, back.allowed) == ("Carlinhos precisa voltar para dentro_do_lago", True)


def test_within_the_limit_it_goes_where_it_likes(axolotl: AgentProfile) -> None:
    out = WorldState({"carlinhos": GARDEN}, last_home={"carlinhos": SimTime(1, 11 * 60 + 30)})

    assert judge(Attempt("carlinhos", Action.MOVE, FENCE), axolotl, out, NOON).allowed


def test_company_lifts_the_time_limit(axolotl: AgentProfile) -> None:
    friendly = replace(axolotl, relations={"mae": Relation(trusts=0.8)})
    out = WorldState(
        {"carlinhos": GARDEN, "mae": GARDEN}, last_home={"carlinhos": SimTime(1, 6 * 60)}
    )

    assert judge(Attempt("carlinhos", Action.MOVE, FENCE), friendly, out, NOON).allowed


def test_outside_its_hours_it_stays_put(owl: AgentProfile) -> None:
    resting = WorldState({"peninha": HIGH_BRANCH})

    flying = judge(Attempt("peninha", Action.MOVE, SHELTER), owl, resting, NOON)
    watching = judge(Attempt("peninha", Action.OBSERVE), owl, resting, NOON)

    assert (flying.reason, watching.allowed) == ("Peninha fica recolhida fora do seu horario", True)


def test_resting_it_may_still_say_something_short(owl: AgentProfile) -> None:
    resting = WorldState({"peninha": HIGH_BRANCH})

    assert judge(
        Attempt("peninha", Action.SPEAK, "filhote", "Cuidado!"), owl, resting, NOON
    ).allowed


def test_by_day_danger_in_her_sight_to_the_cub_makes_her_warn_from_the_branch() -> None:
    trail = InMemoryAuditTrail()
    loop = build_loop(7, trail, read_sheets())
    loop.society.state.positions.update({"peninha": HIGH_BRANCH})
    cub = WorldEvent("c1", EventKind.ENTERED_AREA, "filhote", GARDEN, NOON, "a filhote brincou")
    danger = WorldEvent(
        "p1", EventKind.PREDATOR_APPEARED, "predador", GARDEN, NOON, "o predador apareceu"
    )

    loop.handle(cub)
    loop.handle(danger)

    said = [e.text for e in trail.entries if e.stage is Stage.SPEECH and e.agent == "peninha"]
    assert (len(said), loop.society.state.positions["peninha"]) == (1, HIGH_BRANCH)
    assert said[0].count("Cuidado") == 1


def test_by_day_far_from_danger_she_keeps_resting() -> None:
    loop = build_loop(7, InMemoryAuditTrail(), read_sheets())
    loop.society.state.positions.update({"peninha": HIGH_BRANCH, "filhote": FENCE})
    danger = WorldEvent("p1", EventKind.PREDATOR_APPEARED, "predador", PASSAGE, NOON, "o predador")

    loop.handle(danger)

    plan = loop.society.profiles["peninha"].plan
    assert (plan.reaction if plan else "") != "avisar"


def test_at_night_it_is_free_to_move(owl: AgentProfile) -> None:
    awake = WorldState({"peninha": HIGH_BRANCH})

    assert judge(Attempt("peninha", Action.MOVE, SHELTER), owl, awake, MIDNIGHT_ISH).allowed


def test_resting_out_of_hours_it_may_still_go_home(owl: AgentProfile) -> None:
    caught_out = WorldState({"peninha": SHELTER})

    assert judge(Attempt("peninha", Action.MOVE, HIGH_BRANCH), owl, caught_out, NOON).allowed


def test_walking_follows_routes_not_the_view_from_the_branch(owl: AgentProfile) -> None:
    awake = WorldState({"peninha": HIGH_BRANCH})

    assert not judge(Attempt("peninha", Action.MOVE, FENCE), owl, awake, MIDNIGHT_ISH).allowed


def test_a_longer_sight_notices_movement_two_places_away() -> None:
    positions = {"jurema": SHELTER, "mae": SHELTER}
    predator = WorldEvent(
        "e1", EventKind.PREDATOR_APPEARED, "predador", FENCE, NOON, "o predador apareceu"
    )

    assert perceivers(predator, positions, {"jurema": 2}) == ["jurema"]


def test_from_the_high_branch_the_garden_and_the_lake_are_in_view() -> None:
    entered = WorldEvent("e1", EventKind.ENTERED_AREA, "mae", IN_THE_LAKE, NOON, "a mae nadou")

    assert perceivers(entered, {"peninha": HIGH_BRANCH, "mae": IN_THE_LAKE}) == ["mae", "peninha"]
