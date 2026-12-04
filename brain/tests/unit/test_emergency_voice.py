import pytest

from src.application.emergency_inbox import EmergencyInbox
from src.application.emergency_voice import EmergencyVoice, elapsed_words
from src.domain.emergency import Emergencies

TEMPLATE = "(URGENTE:\n{emergencies}\nResolva.)"
FIRE_DESCRIPTION = "o canteiro de flores está pegando fogo"


class FakeClock:
    """A clock the test moves by hand."""

    def __init__(self) -> None:
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def inbox(clock: FakeClock) -> EmergencyInbox:
    return EmergencyInbox(Emergencies(), clock=clock)


@pytest.fixture
def voice(inbox: EmergencyInbox, clock: FakeClock) -> EmergencyVoice:
    return EmergencyVoice(inbox, TEMPLATE, clock=clock)


def test_says_nothing_while_nothing_is_urgent(voice: EmergencyVoice) -> None:
    assert voice.compose() == ""


def test_tells_the_emergency_and_how_long_ago_it_began(
    voice: EmergencyVoice, inbox: EmergencyInbox, clock: FakeClock
) -> None:
    inbox.start("flower_fire", FIRE_DESCRIPTION)
    clock.now += 40

    assert voice.compose() == f"(URGENTE:\n- {FIRE_DESCRIPTION} (começou há 40 segundos)\nResolva.)"


def test_says_nothing_again_once_the_emergency_is_over(
    voice: EmergencyVoice, inbox: EmergencyInbox
) -> None:
    inbox.start("flower_fire", FIRE_DESCRIPTION)
    inbox.end("flower_fire")

    assert voice.compose() == ""


@pytest.mark.parametrize(
    ("seconds", "words"),
    [
        (3.0, "poucos segundos"),
        (40.9, "40 segundos"),
        (61.0, "1 minuto"),
        (185.0, "3 minutos"),
    ],
)
def test_tells_elapsed_time_in_words(seconds: float, words: str) -> None:
    assert elapsed_words(seconds) == words
