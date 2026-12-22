"""The autonomous tick: time passing, sent by the world, lets each agent act on its own
(hunger, tiredness, limits, going home), always judged by the world's rules, logged when
something changes, and saved like any other event."""

import pytest

from src.application.society.garden_scene import at, build_loop, first_day, resume_loop
from src.application.society.social_loop import SocialLoop
from src.application.society.world_session import SocietyWorldSession
from src.domain.society.audit import AuditEntry, Stage
from src.domain.society.garden_map import GARDEN, HIGH_BRANCH, IN_THE_LAKE, LAKE_SHORE, SHELTER
from src.domain.society.profile import EmotionalState
from src.domain.society.sim_time import SimTime
from src.domain.society.world_event import EventKind, WorldEvent
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_sheets import read_sheets
from src.infrastructure.society_store import InMemorySocietyStore

SEED = 7


def tick(number: int, when: SimTime) -> WorldEvent:
    return WorldEvent(f"t{number}", EventKind.TICK, "world", GARDEN, when, "o tempo passa")


def entered(number: int, agent: str, place: str, when: SimTime) -> WorldEvent:
    return WorldEvent(f"m{number}", EventKind.ENTERED_AREA, agent, place, when, f"{agent} foi")


def of(entries: list[AuditEntry], agent: str, stage: Stage) -> list[AuditEntry]:
    return [e for e in entries if e.agent == agent and e.stage is stage]


@pytest.fixture
def garden() -> tuple[SocialLoop, InMemoryAuditTrail]:
    trail = InMemoryAuditTrail()
    return build_loop(SEED, trail, read_sheets()), trail


def test_time_passing_is_not_a_memory(garden: tuple[SocialLoop, InMemoryAuditTrail]) -> None:
    loop, _ = garden
    before = {a: len(m.all()) for a, m in loop.society.memories.items()}

    loop.handle(tick(1, at(1, 6, 30)))

    observations = {
        a: len([e for e in m.all() if e.summary == "vi: o tempo passa"])
        for a, m in loop.society.memories.items()
    }
    assert set(observations.values()) == {0}
    assert before.keys() == observations.keys()


def test_hunger_grows_with_the_hours(garden: tuple[SocialLoop, InMemoryAuditTrail]) -> None:
    loop, _ = garden
    loop.handle(tick(1, at(1, 6)))
    before = loop.society.profiles["eva"].emotion.hunger

    loop.handle(tick(2, at(1, 7)))

    assert loop.society.profiles["eva"].emotion.hunger == pytest.approx(before + 0.1)


def test_a_hungry_animal_goes_where_it_knows_there_is_food(
    garden: tuple[SocialLoop, InMemoryAuditTrail],
) -> None:
    loop, trail = garden
    duck = loop.society.profiles["antonio"]
    duck.feel(EmotionalState(hunger=0.8), at(1, 6), "teste")

    loop.handle(tick(1, at(1, 6, 30)))

    assert [e.text for e in of(trail.entries, "antonio", Stage.PLAN)] == [
        "mudar de rota: ir para jardim"
    ]
    assert loop.society.state.positions["antonio"] == GARDEN


def test_a_hungry_animal_where_there_is_food_eats(
    garden: tuple[SocialLoop, InMemoryAuditTrail],
) -> None:
    loop, trail = garden
    axolotl = loop.society.profiles["carlinhos"]
    axolotl.feel(EmotionalState(hunger=0.8), at(1, 6), "teste")

    loop.handle(tick(1, at(1, 6, 30)))

    assert axolotl.emotion.hunger < 0.8
    assert "comeu" in [e.data["cause"] for e in of(trail.entries, "carlinhos", Stage.EMOTION)]


def test_away_from_the_water_too_long_the_axolotl_heads_back_on_its_own(
    garden: tuple[SocialLoop, InMemoryAuditTrail],
) -> None:
    loop, trail = garden
    loop.handle(entered(1, "carlinhos", LAKE_SHORE, at(1, 7)))
    loop.society.state.positions["antonio"] = GARDEN  # nobody he trusts at the shore

    loop.handle(tick(1, at(1, 8, 30)))

    verdicts = [e.text for e in of(trail.entries, "carlinhos", Stage.VERDICT)]
    assert loop.society.state.positions["carlinhos"] == IN_THE_LAKE
    assert verdicts[-1] == "permitido"


def test_caught_away_from_home_at_dawn_the_owl_flies_back_to_rest(
    garden: tuple[SocialLoop, InMemoryAuditTrail],
) -> None:
    loop, _ = garden
    loop.handle(entered(1, "peninha", SHELTER, at(1, 23)))

    loop.handle(tick(1, at(2, 6, 30)))

    assert loop.society.state.positions["peninha"] == HIGH_BRANCH


def test_resting_outside_its_hours_the_owl_waits_for_the_night_even_hungry(
    garden: tuple[SocialLoop, InMemoryAuditTrail],
) -> None:
    loop, trail = garden
    loop.society.profiles["peninha"].feel(EmotionalState(hunger=0.9), at(1, 6), "teste")

    loop.handle(tick(1, at(1, 12)))

    assert [e.text for e in of(trail.entries, "peninha", Stage.VERDICT)] == ["permitido"]
    assert loop.society.state.positions["peninha"] == HIGH_BRANCH


def test_an_agent_that_keeps_its_plan_leaves_nothing_in_the_log(
    garden: tuple[SocialLoop, InMemoryAuditTrail],
) -> None:
    loop, trail = garden
    loop.handle(tick(1, at(1, 6, 30)))
    plans_after_first = len([e for e in trail.entries if e.stage is Stage.PLAN])

    loop.handle(tick(2, at(1, 7)))

    assert len([e for e in trail.entries if e.stage is Stage.PLAN]) == plans_after_first


def test_a_day_with_ticks_goes_on_after_a_restart_exactly_as_without_one() -> None:
    day = sorted(
        [*first_day(), *(tick(n, at(1, 6, 30).later(30 * n)) for n in range(20))],
        key=lambda e: e.at,
    )
    straight = InMemoryAuditTrail()
    uninterrupted = SocietyWorldSession(build_loop(SEED, straight, read_sheets()))
    for event in day:
        uninterrupted.receive(event)
    store, trail = InMemorySocietyStore(), InMemoryAuditTrail()
    session = SocietyWorldSession(
        build_loop(SEED, trail, read_sheets()), [lambda s: store.save("jardim", s)]
    )
    for event in day[:15]:
        session.receive(event)
    saved = store.load("jardim")
    assert saved is not None

    restarted = SocietyWorldSession(resume_loop(saved, trail))
    for event in day[15:]:
        restarted.receive(event)

    assert [e.narrated() for e in trail.entries] == [e.narrated() for e in straight.entries]
