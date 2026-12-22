import json

import pytest
from pydantic import ValidationError

from src.domain.society.audit import AuditEntry, Stage
from src.domain.society.sim_time import SimTime
from src.domain.society.world_event import EventKind
from src.infrastructure.society_event_message import (
    SocietyThoughtMessage,
    WebSocketSocietyThoughts,
    parse_society_event,
)

MESSAGE = {
    "type": "society_event",
    "event_id": "ev7",
    "kind": "predator_appeared",
    "origin": "predador",
    "place": "passagem",
    "day": 1,
    "minute": 1200,
    "description": "o predador apareceu na passagem",
}


def test_a_valid_message_becomes_a_world_event_keeping_the_raw_json() -> None:
    event = parse_society_event(json.dumps(MESSAGE))

    assert (event.kind, event.at, "raw" in event.audit) == (
        EventKind.PREDATOR_APPEARED,
        SimTime(1, 1200),
        True,
    )


@pytest.mark.parametrize(
    "broken", [{"minute": 1440}, {"kind": "flying_apple"}, {"type": "speech"}, {"day": 0}]
)
def test_a_message_that_breaks_the_protocol_is_refused(broken: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        parse_society_event(json.dumps({**MESSAGE, **broken}))


def test_each_loop_step_goes_to_the_world_as_a_thought() -> None:
    sent: list[SocietyThoughtMessage] = []
    thoughts = WebSocketSocietyThoughts(sent.append)

    thoughts.record(AuditEntry(3, SimTime(1, 1200), Stage.PLAN, "mae", "proteger a filhote"))

    assert sent == [
        SocietyThoughtMessage(
            agent="mae", stage="plano", text="proteger a filhote", day=1, minute=1200
        )
    ]
