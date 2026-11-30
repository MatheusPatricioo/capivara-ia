from datetime import time

import pytest

from src.application.night_owl import NightOwl
from src.domain.world_clock import WorldTime
from tests.fakes.manual_time import ManualTime

NOON = WorldTime(time(12, 0))
EVENING = WorldTime(time(20, 0))
MIDNIGHT = WorldTime(time(0, 0))
WOKEN_SECONDS = 1800.0


class QueuedRolls:
    """The random numbers she draws, in order, so each night's choice is known."""

    def __init__(self, *rolls: float) -> None:
        self._rolls = list(rolls)
        self.drawn = 0

    def __call__(self) -> float:
        self.drawn += 1
        return self._rolls.pop(0)


@pytest.fixture
def manual_time() -> ManualTime:
    return ManualTime()


def owl_with(rolls: QueuedRolls, manual_time: ManualTime, chance: float = 0.25) -> NightOwl:
    return NightOwl(chance, WOKEN_SECONDS, roll=rolls, clock=manual_time.clock)


def test_stays_up_when_the_roll_is_under_the_chance(manual_time: ManualTime) -> None:
    owl = owl_with(QueuedRolls(0.1), manual_time)

    assert owl.stays_up(EVENING)


def test_sleeps_when_the_roll_is_over_the_chance(manual_time: ManualTime) -> None:
    owl = owl_with(QueuedRolls(0.9), manual_time)

    assert not owl.stays_up(EVENING)


def test_chooses_only_once_per_night(manual_time: ManualTime) -> None:
    rolls = QueuedRolls(0.1)
    owl = owl_with(rolls, manual_time)

    owl.stays_up(EVENING)
    owl.stays_up(MIDNIGHT)

    assert rolls.drawn == 1


def test_chooses_again_the_next_night(manual_time: ManualTime) -> None:
    owl = owl_with(QueuedRolls(0.1, 0.9), manual_time)

    owl.stays_up(EVENING)
    owl.stays_up(NOON)

    assert not owl.stays_up(EVENING)


def test_does_not_choose_during_the_day(manual_time: ManualTime) -> None:
    rolls = QueuedRolls()
    owl = owl_with(rolls, manual_time)

    owl.stays_up(NOON)

    assert rolls.drawn == 0


def test_a_chance_of_one_keeps_her_up_every_night(manual_time: ManualTime) -> None:
    owl = owl_with(QueuedRolls(0.999), manual_time, chance=1.0)

    assert owl.stays_up(EVENING)


def test_a_chance_of_zero_never_keeps_her_up(manual_time: ManualTime) -> None:
    owl = owl_with(QueuedRolls(0.0), manual_time, chance=0.0)

    assert not owl.stays_up(EVENING)


def test_waking_her_up_keeps_her_up_on_a_sleepy_night(manual_time: ManualTime) -> None:
    owl = owl_with(QueuedRolls(0.9), manual_time)
    owl.stays_up(EVENING)

    owl.wake_up()

    assert owl.stays_up(MIDNIGHT)


def test_she_falls_asleep_again_after_the_woken_time(manual_time: ManualTime) -> None:
    owl = owl_with(QueuedRolls(0.9), manual_time)
    owl.stays_up(EVENING)
    owl.wake_up()

    manual_time.sleep(WOKEN_SECONDS)

    assert not owl.stays_up(MIDNIGHT)


def test_rejects_a_chance_above_one() -> None:
    with pytest.raises(ValueError):
        NightOwl(chance=1.5, woken_seconds=WOKEN_SECONDS)
