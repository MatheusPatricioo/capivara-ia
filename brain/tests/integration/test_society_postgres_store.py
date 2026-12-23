"""The garden society in the real PostgreSQL (test database): what is saved comes back the
same, memories are only added, and a restart from the database goes on the same way."""

import uuid

import pytest

from src.application.society.garden_scene import build_loop, first_day, resume_loop
from src.application.society.journal import (
    Checkpoint,
    Happened,
    ModelAnswer,
    PastAnswer,
    fork,
    replay,
)
from src.application.society.rule_based_mind import RuleBasedPlanner, RuleBasedReflector
from src.application.society.snapshot import SocietySnapshot
from src.application.society.world_session import SocietyWorldSession
from src.domain.society.past_life import PastFinding
from src.infrastructure.settings import Settings
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_journal_store import PostgresSocietyJournal
from src.infrastructure.society_sheets import read_sheets
from src.infrastructure.society_store import PostgresSocietyStore

# A new world for every run, so no test ever deletes rows: the test database only grows.
WORLD = f"jardim_teste_{uuid.uuid4().hex}"
SEED = 7
EVENTS_BEFORE_RESTART = 6


@pytest.fixture
def conninfo(memory_test_settings: Settings) -> str:
    return memory_test_settings.memory_db_conninfo()


@pytest.fixture
def store(conninfo: str) -> PostgresSocietyStore:
    return PostgresSocietyStore(conninfo)


def played_halfway(store: PostgresSocietyStore, trail: InMemoryAuditTrail) -> SocietySnapshot:
    loop = build_loop(SEED, trail, read_sheets())
    session = SocietyWorldSession(loop, [lambda snapshot: store.save(WORLD, snapshot)])
    for event in first_day()[:EVENTS_BEFORE_RESTART]:
        session.receive(event)
    return loop.snapshot()


def load(store: PostgresSocietyStore) -> SocietySnapshot:
    snapshot = store.load(WORLD)
    assert snapshot is not None
    return snapshot


def test_the_society_comes_back_from_the_database_as_it_was_saved(
    store: PostgresSocietyStore, conninfo: str
) -> None:
    live = played_halfway(store, InMemoryAuditTrail())

    reloaded = PostgresSocietyStore(conninfo).load(WORLD)

    assert reloaded == live


def test_sheet_places_sightings_and_positions_come_back_after_a_restart(
    store: PostgresSocietyStore, conninfo: str
) -> None:
    live = played_halfway(store, InMemoryAuditTrail())

    reloaded = resume_loop(load(PostgresSocietyStore(conninfo)), InMemoryAuditTrail()).snapshot()

    mother = {p.agent_id: p for p in reloaded.profiles}["mae"]
    assert mother.core.fears == {p.agent_id: p for p in live.profiles}["mae"].core.fears
    assert {e.episode_id for e in reloaded.episodes} >= {"ini-mae-1"}
    assert reloaded.spatial == live.spatial
    assert any(memory.sightings for memory in reloaded.spatial)
    assert reloaded.state.positions == live.state.positions
    assert reloaded.clock == live.clock


def test_saving_again_adds_no_memory_twice(store: PostgresSocietyStore, conninfo: str) -> None:
    live = played_halfway(store, InMemoryAuditTrail())

    PostgresSocietyStore(conninfo).save(WORLD, live)

    assert len(load(store).episodes) == len(live.episodes)


def test_a_restart_from_the_database_goes_on_like_an_uninterrupted_day(
    store: PostgresSocietyStore, conninfo: str
) -> None:
    trail, straight = InMemoryAuditTrail(), InMemoryAuditTrail()
    played_halfway(store, trail)
    restarted = SocietyWorldSession(resume_loop(load(PostgresSocietyStore(conninfo)), trail))
    uninterrupted = SocietyWorldSession(build_loop(SEED, straight, read_sheets()))

    for event in first_day()[EVENTS_BEFORE_RESTART:]:
        restarted.receive(event)
    for event in first_day():
        uninterrupted.receive(event)

    assert [e.narrated() for e in trail.entries] == [e.narrated() for e in straight.entries]


def test_a_world_journaled_in_the_database_replays_and_forks_without_changing(
    store: PostgresSocietyStore, conninfo: str
) -> None:
    journal = PostgresSocietyJournal(conninfo)
    world = f"{WORLD}_diario"
    loop = build_loop(SEED, InMemoryAuditTrail(), read_sheets())
    journal.append(world, Checkpoint(loop.snapshot(), with_past=False))
    session = SocietyWorldSession(
        loop,
        [lambda snapshot: store.save(world, snapshot)],
        [lambda event: journal.append(world, Happened(event))],
    )
    for event in first_day():
        session.receive(event)
    original = journal.entries(world)

    replayed = replay(
        original, RuleBasedPlanner(), InMemoryAuditTrail(), None, RuleBasedReflector()
    )
    fork(world, f"{world}_b", 3, store, journal, RuleBasedPlanner(), InMemoryAuditTrail())

    assert replayed.snapshot().state == loop.snapshot().state
    assert journal.entries(world) == original
    assert store.load(f"{world}_b") is not None


def test_the_local_model_answers_and_the_mother_findings_are_journaled_in_the_database(
    conninfo: str,
) -> None:
    journal = PostgresSocietyJournal(conninfo)
    world = f"{WORLD}_modelo"
    entries = [
        Checkpoint(build_loop(SEED, InMemoryAuditTrail(), read_sheets()).snapshot(), True, True),
        PastAnswer("a cerca abriu", (PastFinding("no cerebro antigo pesquisei cercas", ("u",)),)),
        ModelAnswer("qual reacao?", {"reacao": "observar: observar"}),
        ModelAnswer("qual reacao?", None),
    ]

    for entry in entries:
        journal.append(world, entry)

    assert journal.entries(world) == entries
