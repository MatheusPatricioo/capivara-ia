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

from src.application.society.model_mind import ModelChooser, ModelReflector
from src.application.society.ports import (
    AuditTrail,
    Body,
    PastLife,
    Planner,
    Reflector,
    SocietyStore,
)
from src.application.society.rule_based_mind import RuleBasedPlanner, RuleBasedReflector
from src.application.society.snapshot import SocietySnapshot
from src.application.society.social_loop import SocialLoop
from src.application.society.world_session import SocietyWorldSession
from src.domain.language_model import (
    ChatMessage,
    LanguageModelError,
    StructuredLanguageModel,
    StructuredReply,
)
from src.domain.society.past_life import PastFinding
from src.domain.society.world_event import WorldEvent


@dataclass(frozen=True)
class Checkpoint:
    snapshot: SocietySnapshot
    with_past: bool = True
    """Whether the world ran with the older brain's tool, so a replay asks it the same."""
    with_model: bool = False
    """Whether a local model chose and reflected, so a replay takes its journaled answers."""


@dataclass(frozen=True)
class Happened:
    event: WorldEvent


@dataclass(frozen=True)
class PastAnswer:
    """What the older brain answered, so a replay never reads its files again."""

    cue: str
    found: tuple[PastFinding, ...]


@dataclass(frozen=True)
class ModelAnswer:
    """What the local model answered (None when it failed), so a replay never asks it."""

    prompt: str
    data: dict[str, object] | None


JournalEntry = Checkpoint | Happened | PastAnswer | ModelAnswer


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


class JournalingModel:
    """The local model, with each answer (or failure) written to the journal as it comes."""

    def __init__(
        self, inner: StructuredLanguageModel, record: Callable[[JournalEntry], None]
    ) -> None:
        self._inner = inner
        self._record = record

    def complete_json(
        self, messages: list[ChatMessage], schema: dict[str, object]
    ) -> StructuredReply:
        try:
            reply = self._inner.complete_json(messages, schema)
        except LanguageModelError:
            self._record(ModelAnswer(_prompt(messages), None))
            raise
        self._record(ModelAnswer(_prompt(messages), reply.data))
        return reply


class RecordedModel:
    """The local model's answers as the journal kept them, in the order they were given."""

    def __init__(self, answers: Iterable[ModelAnswer]) -> None:
        self._answers = deque(answers)

    def complete_json(
        self, messages: list[ChatMessage], schema: dict[str, object]
    ) -> StructuredReply:
        if not self._answers:
            raise JournalError("the journal has no more answers of the local model")
        answer = self._answers.popleft()
        if answer.prompt != _prompt(messages):
            raise JournalError("the replay asked the local model something else")
        if answer.data is None:
            raise LanguageModelError("the local model failed here when the world lived")
        return StructuredReply(answer.data)


def _prompt(messages: list[ChatMessage]) -> str:
    return messages[-1].content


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
    thoughts: list[ModelAnswer] = []
    for entry in entries[start + 1 :]:
        if isinstance(entry, Checkpoint) or (isinstance(entry, Happened) and seen == target):
            break
        if isinstance(entry, Happened):
            events.append(entry.event)
            seen += 1
        if isinstance(entry, PastAnswer):
            answers.append(entry)
        if isinstance(entry, ModelAnswer):
            thoughts.append(entry)
    if checkpoint.with_model:
        model = RecordedModel(thoughts)
        planner = RuleBasedPlanner(ModelChooser(model))
        reflector = None if reflector is None else ModelReflector(model, reflector)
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


def relive(entries: list[JournalEntry], trail: AuditTrail, reflection: bool = True) -> SocialLoop:
    """The world's whole life lived again, one stretch per brain start (a checkpoint up to
    the next), so the trail gets all it lived, not only what came after its last restart."""
    starts = [index for index, entry in enumerate(entries) if isinstance(entry, Checkpoint)]
    if not starts:
        raise JournalError("the journal starts without a checkpoint")
    stretches = zip(starts, [*starts[1:], len(entries)], strict=True)
    loops = [
        replay(
            entries[start:end],
            RuleBasedPlanner(),
            trail,
            reflector=RuleBasedReflector() if reflection else None,
        )
        for start, end in stretches
    ]
    return loops[-1]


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
