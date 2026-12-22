import pytest

from src.application.society.garden_scene import at, build_loop
from src.application.society.social_loop import SocialLoop
from src.application.society.world_session import SocietyWorldSession
from src.domain.society.audit import Stage
from src.domain.society.garden_map import GARDEN, PASSAGE
from src.domain.society.profile import Action
from src.domain.society.world_event import EventKind, WorldEvent
from src.domain.society.world_rules import Attempt, Verdict
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_event_message import (
    SocietyActionMessage,
    SocietyEventMessage,
    WebSocketSocietyBody,
)
from src.infrastructure.society_sheets import read_sheets
from src.infrastructure.world_messages import NoticedMessage
from src.run_society_world import society_events_to

WOKE_UP = "acordou com as lembrancas de ontem"


def dawn(day: int) -> WorldEvent:
    return WorldEvent(f"d{day}", EventKind.DAY_STARTED, "world", GARDEN, at(day, 6), "amanheceu")


@pytest.fixture
def trail() -> InMemoryAuditTrail:
    return InMemoryAuditTrail()


@pytest.fixture
def session(trail: InMemoryAuditTrail) -> SocietyWorldSession:
    return SocietyWorldSession(build_loop(7, trail, read_sheets()))


def test_a_blocked_action_reaches_the_world_as_blocked() -> None:
    sent: list[SocietyActionMessage] = []
    body = WebSocketSocietyBody(sent.append)

    body.perform(
        Attempt("filhote", Action.CROSS, PASSAGE),
        Verdict(False, "o predador guarda a passagem"),
        at(1, 18, 30),
    )

    assert (sent[0].agent, sent[0].allowed, sent[0].reason, sent[0].minute) == (
        "filhote",
        False,
        "o predador guarda a passagem",
        1110,
    )


def test_a_new_simulated_day_wakes_everyone_with_yesterday(
    session: SocietyWorldSession, trail: InMemoryAuditTrail
) -> None:
    session.receive(dawn(1))
    session.receive(dawn(2))

    woke = [e for e in trail.entries if e.stage is Stage.EVENT]
    assert [e.at.day for e in woke] == [1, 2]


def wake_ups(loop: SocialLoop) -> list[str]:
    changes = [c for p in loop.society.profiles.values() for c in p.changes]
    return [c.reason for c in changes if c.reason == WOKE_UP]


def test_only_a_later_dawn_wakes_everyone_up(trail: InMemoryAuditTrail) -> None:
    loop = build_loop(7, trail, read_sheets())
    session = SocietyWorldSession(loop)

    session.receive(dawn(1))
    session.receive(dawn(1))
    first_day = len(wake_ups(loop))
    session.receive(dawn(2))

    assert (first_day, len(wake_ups(loop))) == (0, len(loop.society.profiles))


def test_only_garden_events_reach_the_society(
    session: SocietyWorldSession, trail: InMemoryAuditTrail
) -> None:
    receive = society_events_to(session)
    receive(NoticedMessage(thing="pond", description="o lago"))
    receive(
        SocietyEventMessage(
            event_id="w1",
            kind=EventKind.ENTERED_AREA,
            origin="mae",
            place="cerca",
            day=1,
            minute=540,
            description="a mae chegou perto da cerca",
        )
    )

    assert [e.text for e in trail.entries if e.stage is Stage.EVENT] == [
        "a mae chegou perto da cerca"
    ]
