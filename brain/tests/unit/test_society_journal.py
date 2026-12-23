"""Replay and fork: a world's journal lives it again with the same audit log and the same
state, up to any event, across restarts, and a fork never changes the original line."""

import json

import psycopg
import pytest

from src.application.society.garden_scene import at, build_loop, first_day, resume_loop
from src.application.society.journal import (
    Checkpoint,
    Happened,
    JournalEntry,
    JournalError,
    JournalingPastLife,
    PastAnswer,
    RecordedPastLife,
    fork,
    replay,
)
from src.application.society.rule_based_mind import RuleBasedPlanner, RuleBasedReflector
from src.application.society.social_loop import SocialLoop
from src.application.society.world_session import SocietyWorldSession
from src.domain.society.garden_map import FENCE, GARDEN
from src.domain.society.past_life import PastFinding
from src.domain.society.world_event import EventKind, WorldEvent
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_journal_store import InMemorySocietyJournal, from_row, to_row
from src.infrastructure.society_sheets import read_sheets
from src.infrastructure.society_store import InMemorySocietyStore
from src.run_society_replay import same_state
from src.run_society_world import JournalWriter

SEED = 7
WORLD = "jardim"
OLD_FENCE = "no cerebro antigo pesquisei cercas de jardim (cercas)"
FOUND = PastFinding(OLD_FENCE, ("https://exemplo.org/cercas",))


class OldBrain:
    def recall(self, cue: str, limit: int) -> list[PastFinding]:
        return [FOUND][:limit]


def live(
    journal: InMemorySocietyJournal, events: list[WorldEvent], loop: SocialLoop | None = None
) -> tuple[SocialLoop, InMemoryAuditTrail]:
    """A world as the brain runs it: a checkpoint, then each event journaled as it comes."""
    trail = InMemoryAuditTrail()
    past = JournalingPastLife(OldBrain(), lambda entry: journal.append(WORLD, entry))
    world = (
        build_loop(SEED, trail, read_sheets(), past_life=past)
        if loop is None
        else resume_loop(loop.snapshot(), trail, past_life=past)
    )
    journal.append(WORLD, Checkpoint(world.snapshot()))
    session = SocietyWorldSession(world, on_event=[lambda e: journal.append(WORLD, Happened(e))])
    for event in events:
        session.receive(event)
    return world, trail


def again(entries: list[JournalEntry], upto: int | None = None) -> tuple[SocialLoop, list[str]]:
    trail = InMemoryAuditTrail()
    loop = replay(entries, RuleBasedPlanner(), trail, upto, RuleBasedReflector())
    return loop, [e.narrated() for e in trail.entries]


def fence(number: int, hour: int) -> WorldEvent:
    return WorldEvent(
        f"f{number}", EventKind.FENCE_OPENED, "world", FENCE, at(1, hour), "a cerca abriu"
    )


@pytest.fixture
def journal() -> InMemorySocietyJournal:
    return InMemorySocietyJournal()


def test_a_replay_tells_the_same_story_and_ends_in_the_same_state(
    journal: InMemorySocietyJournal,
) -> None:
    world, trail = live(journal, first_day())

    loop, story = again(journal.entries(WORLD))

    assert story == [e.narrated() for e in trail.entries]
    assert same_state(loop.snapshot(), world.snapshot())


def test_a_replay_can_stop_at_any_event(journal: InMemorySocietyJournal) -> None:
    events = first_day()
    live(journal, events)
    shorter, _ = live(InMemorySocietyJournal(), events[:3])

    loop, _ = again(journal.entries(WORLD), upto=3)

    assert same_state(loop.snapshot(), shorter.snapshot())


def test_a_replay_crosses_a_restart_from_its_checkpoint(journal: InMemorySocietyJournal) -> None:
    events = first_day()
    before, _ = live(journal, events[:3])
    after, _ = live(journal, events[3:], loop=before)

    loop, _ = again(journal.entries(WORLD))

    assert same_state(loop.snapshot(), after.snapshot())


def test_the_older_brain_is_answered_by_the_journal_not_read_again(
    journal: InMemorySocietyJournal,
) -> None:
    live(journal, [fence(1, 9)])

    loop, _ = again(journal.entries(WORLD))

    answers = [e for e in journal.entries(WORLD) if isinstance(e, PastAnswer)]
    remembered = [e.summary for e in loop.society.memories["mae"].all()]
    assert (answers[0].found, OLD_FENCE in remembered) == ((FOUND,), True)


def test_an_answer_journaled_before_sources_existed_still_reads() -> None:
    entry = from_row("past_answer", {"cue": "a cerca abriu", "lines": [OLD_FENCE]})

    assert entry == PastAnswer("a cerca abriu", (PastFinding(OLD_FENCE),))


def test_a_replay_that_asks_something_else_of_the_older_brain_stops() -> None:
    recorded = RecordedPastLife([PastAnswer("a cerca abriu", (FOUND,))])

    with pytest.raises(JournalError):
        recorded.recall("o predador apareceu", 2)


def test_a_fork_lives_its_own_line_and_the_original_never_changes(
    journal: InMemorySocietyJournal,
) -> None:
    store = InMemorySocietyStore()
    world, _ = live(journal, first_day())
    store.save(WORLD, world.snapshot())
    original = journal.entries(WORLD)

    fork(WORLD, "jardim_b", 3, store, journal, RuleBasedPlanner(), InMemoryAuditTrail())
    forked = store.load("jardim_b")
    assert forked is not None
    resume_loop(forked, InMemoryAuditTrail(), past_life=OldBrain()).handle(fence(9, 12))

    saved = store.load(WORLD)
    assert saved is not None
    assert journal.entries(WORLD) == original
    assert same_state(saved, world.snapshot())
    assert isinstance(journal.entries("jardim_b")[0], Checkpoint)


def test_a_fork_never_overwrites_a_world(journal: InMemorySocietyJournal) -> None:
    store = InMemorySocietyStore()
    world, _ = live(journal, first_day())
    store.save("jardim_b", world.snapshot())

    with pytest.raises(JournalError):
        fork(WORLD, "jardim_b", 3, store, journal, RuleBasedPlanner(), InMemoryAuditTrail())


def test_a_replay_past_the_journal_is_refused(journal: InMemorySocietyJournal) -> None:
    live(journal, first_day()[:2])

    with pytest.raises(JournalError):
        again(journal.entries(WORLD), upto=5)


def test_every_kind_of_entry_survives_being_stored_as_json(
    journal: InMemorySocietyJournal,
) -> None:
    live(journal, [fence(1, 9)])
    entries = journal.entries(WORLD)

    stored = [from_row(*json.loads(json.dumps(to_row(e)))) for e in entries]

    assert {type(e) for e in stored} == {Checkpoint, Happened, PastAnswer}
    assert stored == entries


class FlakyJournal(InMemorySocietyJournal):
    """Fails the first write after it is told to, then works again."""

    def __init__(self) -> None:
        super().__init__()
        self.fail_next = False

    def append(self, world_id: str, entry: JournalEntry) -> None:
        if self.fail_next:
            self.fail_next = False
            raise psycopg.OperationalError("banco fora")
        super().append(world_id, entry)


def test_after_a_failed_write_the_journal_starts_again_from_a_checkpoint() -> None:
    journal = FlakyJournal()
    writer = JournalWriter(journal, WORLD)
    loop = build_loop(SEED, InMemoryAuditTrail(), read_sheets())
    writer.start(loop)
    walk = WorldEvent("m1", EventKind.ENTERED_AREA, "filhote", GARDEN, at(1, 8), "andou")

    journal.fail_next = True
    writer.heard(walk)
    writer.heard(walk)

    kinds = [to_row(e)[0] for e in journal.entries(WORLD)]
    assert kinds == ["checkpoint", "checkpoint", "event"]
