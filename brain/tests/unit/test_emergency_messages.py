import json
import logging

import pytest

from src.infrastructure.world_event_router import WorldEventRouter
from src.infrastructure.world_messages import (
    EmergencyEndedMessage,
    EmergencyStartedMessage,
    parse_world_event,
)

FIRE_DESCRIPTION = "o canteiro de flores está pegando fogo"


def payload(**fields: object) -> str:
    return json.dumps(fields)


@pytest.fixture
def router() -> WorldEventRouter:
    return WorldEventRouter(on_noticed=lambda event: None)


def test_parses_an_emergency_that_started() -> None:
    event = parse_world_event(
        payload(type="emergency_started", kind="flower_fire", description=FIRE_DESCRIPTION)
    )

    assert event == EmergencyStartedMessage(kind="flower_fire", description=FIRE_DESCRIPTION)


def test_ignores_an_emergency_without_a_description() -> None:
    event = parse_world_event(
        payload(type="emergency_started", kind="flower_fire", description=" ")
    )

    assert event is None


def test_parses_an_emergency_that_ended_with_its_losses() -> None:
    event = parse_world_event(
        payload(type="emergency_ended", kind="flower_fire", lost=2, at_stake=12)
    )

    assert event == EmergencyEndedMessage(kind="flower_fire", lost=2, at_stake=12)


def test_an_ended_emergency_without_losses_lost_nothing() -> None:
    event = parse_world_event(payload(type="emergency_ended", kind="flower_fire"))

    assert event == EmergencyEndedMessage(kind="flower_fire", lost=0, at_stake=0)


def test_ignores_more_losses_than_what_was_at_stake() -> None:
    event = parse_world_event(
        payload(type="emergency_ended", kind="flower_fire", lost=13, at_stake=12)
    )

    assert event is None


def test_ignores_negative_losses() -> None:
    event = parse_world_event(
        payload(type="emergency_ended", kind="flower_fire", lost=-1, at_stake=12)
    )

    assert event is None


def test_hands_a_started_emergency_to_the_registered_handler(router: WorldEventRouter) -> None:
    started: list[tuple[str, str]] = []
    router.when_emergency_started(lambda kind, description: started.append((kind, description)))

    router.route(EmergencyStartedMessage(kind="flower_fire", description=FIRE_DESCRIPTION))

    assert started == [("flower_fire", FIRE_DESCRIPTION)]


def test_hands_an_ended_emergency_with_its_losses(router: WorldEventRouter) -> None:
    ended: list[tuple[str, int, int]] = []
    router.when_emergency_ended(lambda kind, lost, at_stake: ended.append((kind, lost, at_stake)))

    router.route(EmergencyEndedMessage(kind="flower_fire", lost=2, at_stake=12))

    assert ended == [("flower_fire", 2, 12)]


def test_warns_when_nobody_handles_a_started_emergency(
    router: WorldEventRouter, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        router.route(EmergencyStartedMessage(kind="flower_fire", description=FIRE_DESCRIPTION))

    assert "An emergency started, but nobody handles it" in caplog.text


def test_warns_when_nobody_handles_an_ended_emergency(
    router: WorldEventRouter, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        router.route(EmergencyEndedMessage(kind="flower_fire", lost=0, at_stake=12))

    assert "An emergency ended, but nobody handles it" in caplog.text
