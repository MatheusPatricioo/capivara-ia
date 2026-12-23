"""The journal of a world, to replay it and to fork it without touching the original.

A world's journal is what it lived, in order: a checkpoint (the whole state) every time the
brain starts it, every event the world sent, and every answer the older brain gave the
mother. Replaying a journal from its last checkpoint gives back the same audit log and the
same state, because the loop is deterministic given its state, its random state, the
events and those answers. A fork replays the original up to a chosen event and starts a
new world there: the original's journal and state are only read.
"""

import copy
from collections import deque
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from typing import Protocol

from src.application.society.ports import (
    AuditTrail,
    Body,
    PastLife,
    Planner,
    Reflector,
    SocietyStore,
)
from src.application.society.snapshot import SocietySnapshot
from src.application.society.social_loop import SocialLoop
from src.application.society.world_session import SocietyWorldSession
from src.domain.society.past_life import PastFinding
from src.domain.society.world_event import WorldEvent


@dataclass(frozen=True)
class Checkpoint:
    snapshot: SocietySnapshot
    with_past: bool = True
    """Whether the world ran with the older brain's tool, so a replay asks it the same."""


@dataclass(frozen=True)
class Happened:
    event: WorldEvent


@dataclass(frozen=True)
class PastAnswer:
    """What the older brain answered, so a replay never reads its files again."""

    cue: str
    found: tuple[PastFinding, ...]


JournalEntry = Checkpoint | Happened | PastAnswer


class JournalError(ValueError):
    """A journal that cannot be replayed to the point asked, or a fork that would overwrite."""


class SocietyJournal(Protocol):
    def append(self, world_id: str, entry: JournalEntry) -> None: ...

    def entries(self, world_id: str) -> list[JournalEntry]:
        """The world's journal in the order it was written; empty for an unknown world."""
        ...


class JournalingPastLife:
    """The older brain, with each answer written to the journal as it is given."""

    def __init__(self, inner: PastLife, record: Callable[[JournalEntry], None]) -> None:
        self._inner = inner
        self._record = record

    def recall(self, cue: str, limit: int) -> list[PastFinding]:
        found = self._inner.recall(cue, limit)
        self._record(PastAnswer(cue, tuple(found)))
        return found


class RecordedPastLife:
    """The older brain's answers as the journal kept them, in the order they were given."""

    def __init__(self, answers: Iterable[PastAnswer]) -> None:
        self._answers = deque(answers)

    def recall(self, cue: str, limit: int) -> list[PastFinding]:
        if not self._answers:
            raise JournalError(f"the journal has no answer of the older brain for '{cue}'")
        answer = self._answers.popleft()
        if answer.cue != cue:
            raise JournalError(f"the journal answered '{answer.cue}', the replay asked '{cue}'")
        return list(answer.found)[:limit]


def events_in(entries: list[JournalEntry]) -> int:
    return sum(isinstance(e, Happened) for e in entries)


def replay(
    entries: list[JournalEntry],
    planner: Planner,
    trail: AuditTrail,
    upto: int | None = None,
    reflector: Reflector | None = None,
    body: Body | None = None,
) -> SocialLoop:
    """The world after its first `upto` events (all of them by default), lived again from
    the last checkpoint before that point, in a fresh mind just as the brain had then."""
    target = events_in(entries) if upto is None else upto
    checkpoint, start, seen = _last_checkpoint(entries, target)
    events: list[WorldEvent] = []
    answers: list[PastAnswer] = []
    for entry in entries[start + 1 :]:
        if isinstance(entry, Checkpoint) or (isinstance(entry, Happened) and seen == target):
            break
        if isinstance(entry, Happened):
            events.append(entry.event)
            seen += 1
        if isinstance(entry, PastAnswer):
            answers.append(entry)
    loop = SocialLoop.resume(
        copy.deepcopy(checkpoint.snapshot),  # the live loop changes it; the journal must not
        planner,
        trail,
        reflector,
        body,
        RecordedPastLife(answers) if checkpoint.with_past else None,
    )
    session = SocietyWorldSession(loop)
    for event in events:
        session.receive(event)
    return loop


def _last_checkpoint(entries: list[JournalEntry], target: int) -> tuple[Checkpoint, int, int]:
    """Where the last checkpoint at or before the target event is, and how many events came
    before it."""
    if target < 0 or target > events_in(entries):
        raise JournalError(f"the journal has {events_in(entries)} events, not {target}")
    found: tuple[Checkpoint, int, int] | None = None
    seen = 0
    for index, entry in enumerate(entries):
        if isinstance(entry, Happened):
            seen += 1
        if seen > target:
            break
        if isinstance(entry, Checkpoint):
            found = (entry, index, seen)
    if found is None:
        raise JournalError("the journal starts without a checkpoint")
    return found


def fork(
    source: str,
    new_world: str,
    upto: int | None,
    store: SocietyStore,
    journal: SocietyJournal,
    planner: Planner,
    trail: AuditTrail,
    reflector: Reflector | None = None,
) -> SocietySnapshot:
    """A new world that starts where source was after upto events. The source is only
    read; a name already in use is refused, so no world is ever overwritten."""
    if new_world == source or store.load(new_world) is not None or journal.entries(new_world):
        raise JournalError(f"the world '{new_world}' already exists")
    loop = replay(journal.entries(source), planner, trail, upto, reflector)
    snapshot = loop.snapshot()
    journal.append(new_world, Checkpoint(snapshot))
    store.save(new_world, snapshot)
    return snapshot
