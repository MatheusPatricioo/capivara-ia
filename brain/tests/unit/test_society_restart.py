"""A restart in the middle of the garden's day: the society saved after each event wakes up
with all its history and lives the rest of the day exactly as if it had never stopped."""

import pytest

from src.application.society.garden_scene import build_loop, first_day, resume_loop
from src.application.society.snapshot import SocietySnapshot
from src.application.society.world_session import SocietyWorldSession
from src.domain.society.audit import AuditEntry
from src.domain.society.episode import MemoryKind
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_sheets import read_sheets
from src.infrastructure.society_store import InMemorySocietyStore

WORLD = "jardim"
SEED = 7
EVENTS_BEFORE_RESTART = 6


def uninterrupted_day() -> list[AuditEntry]:
    trail = InMemoryAuditTrail()
    session = SocietyWorldSession(build_loop(SEED, trail, read_sheets()))
    for event in first_day():
        session.receive(event)
    return trail.entries


def load(store: InMemorySocietyStore) -> SocietySnapshot:
    snapshot = store.load(WORLD)
    assert snapshot is not None
    return snapshot


@pytest.fixture
def saved_halfway() -> tuple[InMemorySocietyStore, InMemoryAuditTrail, SocietySnapshot]:
    store, trail = InMemorySocietyStore(), InMemoryAuditTrail()
    loop = build_loop(SEED, trail, read_sheets())
    session = SocietyWorldSession(loop, [lambda snapshot: store.save(WORLD, snapshot)])
    for event in first_day()[:EVENTS_BEFORE_RESTART]:
        session.receive(event)
    return store, trail, loop.snapshot()


def test_the_day_goes_on_after_a_restart_exactly_as_without_one(
    saved_halfway: tuple[InMemorySocietyStore, InMemoryAuditTrail, SocietySnapshot],
) -> None:
    store, trail, _ = saved_halfway
    restarted = SocietyWorldSession(resume_loop(load(store), trail))

    for event in first_day()[EVENTS_BEFORE_RESTART:]:
        restarted.receive(event)

    assert [e.narrated() for e in trail.entries] == [e.narrated() for e in uninterrupted_day()]


def test_the_saved_society_keeps_memories_beliefs_relations_plans_places_and_clock(
    saved_halfway: tuple[InMemorySocietyStore, InMemoryAuditTrail, SocietySnapshot],
) -> None:
    store, _, live = saved_halfway

    saved = load(store)

    assert saved == live


def test_places_and_sightings_survive_a_restart(
    saved_halfway: tuple[InMemorySocietyStore, InMemoryAuditTrail, SocietySnapshot],
) -> None:
    store, trail, live = saved_halfway

    resumed = resume_loop(load(store), trail).snapshot()

    assert resumed.spatial == live.spatial
    assert any(memory.sightings for memory in resumed.spatial)


def test_a_world_saved_before_new_sheets_welcomes_the_newcomers() -> None:
    founders = [s for s in read_sheets() if s.agent_id in ("eva", "filhote", "mae", "predador")]
    old = build_loop(SEED, InMemoryAuditTrail(), founders)
    old.handle(first_day()[0])

    resumed = resume_loop(old.snapshot(), InMemoryAuditTrail(), newcomers=read_sheets())

    assert sorted(resumed.society.profiles) == sorted(s.agent_id for s in read_sheets())
    assert resumed.society.state.positions["carlinhos"] == "dentro_do_lago"
    assert resumed.society.memories["carlinhos"].all() == []


def test_a_world_never_saved_loads_as_nothing() -> None:
    assert InMemorySocietyStore().load(WORLD) is None


def test_a_saved_copy_does_not_change_when_the_live_society_goes_on(
    saved_halfway: tuple[InMemorySocietyStore, InMemoryAuditTrail, SocietySnapshot],
) -> None:
    store, _, live = saved_halfway

    live.state.positions["mae"] = "floresta"

    assert load(store).state.positions["mae"] != "floresta"


def test_heard_and_lived_memories_keep_their_kind(
    saved_halfway: tuple[InMemorySocietyStore, InMemoryAuditTrail, SocietySnapshot],
) -> None:
    _, _, live = saved_halfway

    kinds = {e.kind for e in live.episodes}

    assert {MemoryKind.OBSERVATION, MemoryKind.CONVERSATION} <= kinds
