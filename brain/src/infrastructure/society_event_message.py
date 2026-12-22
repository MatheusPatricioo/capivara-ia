"""The garden society on the WebSocket: the world reports what happened
(society_event) and the brain tells the world what each agent does (society_action),
allowed or blocked by the rules. Both are checked by Pydantic; the world decides nothing.

Example event: {"type": "society_event", "event_id": "ev7", "kind": "predator_appeared",
"origin": "predador", "place": "passagem", "day": 1, "minute": 1200,
"description": "o predador apareceu na passagem"}
"""

from collections.abc import Callable
from typing import Literal

from pydantic import BaseModel, Field

from src.application.society.snapshot import SocietySnapshot
from src.domain.society.audit import AuditEntry
from src.domain.society.profile import Action
from src.domain.society.sim_time import MINUTES_PER_DAY, SimTime
from src.domain.society.world_event import EventKind, WorldEvent
from src.domain.society.world_rules import Attempt, Verdict


class SocietyEventMessage(BaseModel):
    """Sent by the world when something happens in the garden, for the agents to perceive."""

    type: Literal["society_event"] = "society_event"
    event_id: str = Field(min_length=1, max_length=64)
    kind: EventKind
    origin: str = Field(min_length=1, max_length=32)
    place: str = Field(min_length=1, max_length=32)
    day: int = Field(ge=1)
    minute: int = Field(ge=0, lt=MINUTES_PER_DAY)
    description: str = Field(max_length=300)
    target: str = Field(default="", max_length=32)

    def to_event(self) -> WorldEvent:
        return WorldEvent(
            event_id=self.event_id,
            kind=self.kind,
            origin=self.origin,
            place=self.place,
            at=SimTime(self.day, self.minute),
            description=self.description,
            target=self.target,
            audit={"raw": self.model_dump_json()},
        )


def parse_society_event(raw_json: str) -> WorldEvent:
    """Raises pydantic.ValidationError for a message that breaks the protocol."""
    return SocietyEventMessage.model_validate_json(raw_json).to_event()


class SocietyActionMessage(BaseModel):
    """What one agent does, after the rules judged it. The world carries out an allowed
    action (walks to target, says the words) and shows a blocked one as blocked."""

    type: Literal["society_action"] = "society_action"
    agent: str
    action: Action
    target: str = ""
    """A place for move and cross, a listener for speak."""
    words: str = ""
    allowed: bool
    reason: str
    consequence: str = ""
    day: int = Field(ge=1)
    minute: int = Field(ge=0, lt=MINUTES_PER_DAY)


def society_action_message(attempt: Attempt, verdict: Verdict, at: SimTime) -> SocietyActionMessage:
    return SocietyActionMessage(
        agent=attempt.actor,
        action=attempt.action,
        target=attempt.target,
        words=attempt.words,
        allowed=verdict.allowed,
        reason=verdict.reason,
        consequence=verdict.consequence,
        day=at.day,
        minute=at.minute,
    )


class SocietyThoughtMessage(BaseModel):
    """One step of the social loop (what an agent perceived, recalled, planned or said),
    for the world's thought panel. Agent is empty for the world's own events."""

    type: Literal["society_thought"] = "society_thought"
    agent: str = ""
    stage: str
    text: str
    day: int = Field(ge=1)
    minute: int = Field(ge=0, lt=MINUTES_PER_DAY)


class SocietyStateMessage(BaseModel):
    """Where the society stands after each event (and on connecting): the world sets its
    clock and puts each agent at its place, so a restarted brain and a reopened world agree.
    """

    type: Literal["society_state"] = "society_state"
    day: int = Field(ge=1)
    minute: int = Field(ge=0, lt=MINUTES_PER_DAY)
    positions: dict[str, str]
    """Agent id to place id."""
    fence_open: bool


def society_state_message(snapshot: SocietySnapshot) -> SocietyStateMessage:
    return SocietyStateMessage(
        day=snapshot.clock.day,
        minute=snapshot.clock.minute,
        positions=dict(snapshot.state.positions),
        fence_open=snapshot.state.fence_open,
    )


class WebSocketSocietyThoughts:
    """The AuditTrail port over the world server: every loop step goes to the world."""

    def __init__(self, broadcast: Callable[[SocietyThoughtMessage], None]) -> None:
        self._broadcast = broadcast

    def record(self, entry: AuditEntry) -> None:
        self._broadcast(
            SocietyThoughtMessage(
                agent=entry.agent,
                stage=entry.stage.value,
                text=entry.text,
                day=entry.at.day,
                minute=entry.at.minute,
            )
        )


class WebSocketSocietyBody:
    """The Body port over the world server: every judged action goes to the world."""

    def __init__(self, broadcast: Callable[[SocietyActionMessage], None]) -> None:
        self._broadcast = broadcast

    def perform(self, attempt: Attempt, verdict: Verdict, at: SimTime) -> None:
        self._broadcast(society_action_message(attempt, verdict, at))
