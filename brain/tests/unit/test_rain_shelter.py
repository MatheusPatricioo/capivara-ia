from collections.abc import Sequence

import pytest

from src.application.rain_shelter import RainShelter
from src.domain.rest import Shelter
from src.domain.weather import Sky, Weather

RAIN = Weather(Sky.RAIN, 19.0)
CLEAR = Weather(Sky.CLEAR, 24.0)


class QueuedChoices:
    """The shelters she picks, in order, and what she could pick from each time."""

    def __init__(self, *shelters: Shelter) -> None:
        self._shelters = list(shelters)
        self.offered: list[Sequence[Shelter]] = []

    def __call__(self, shelters: Sequence[Shelter]) -> Shelter:
        self.offered.append(shelters)
        return self._shelters.pop(0)


@pytest.fixture
def choices() -> QueuedChoices:
    return QueuedChoices(Shelter.WINDOW, Shelter.GAZEBO)


@pytest.fixture
def rain_shelter(choices: QueuedChoices) -> RainShelter:
    return RainShelter(choose=choices)


def test_picks_a_shelter_when_the_rain_starts(rain_shelter: RainShelter) -> None:
    assert rain_shelter.shelter_for(RAIN) is Shelter.WINDOW


def test_offers_every_shelter(rain_shelter: RainShelter, choices: QueuedChoices) -> None:
    rain_shelter.shelter_for(RAIN)

    assert set(choices.offered[0]) == set(Shelter)


def test_keeps_the_same_shelter_while_it_rains(
    rain_shelter: RainShelter, choices: QueuedChoices
) -> None:
    rain_shelter.shelter_for(RAIN)
    rain_shelter.shelter_for(RAIN)

    assert len(choices.offered) == 1


def test_picks_again_for_the_next_rain(rain_shelter: RainShelter) -> None:
    rain_shelter.shelter_for(RAIN)
    rain_shelter.shelter_for(CLEAR)

    assert rain_shelter.shelter_for(RAIN) is Shelter.GAZEBO


def test_does_not_pick_on_a_dry_day(rain_shelter: RainShelter, choices: QueuedChoices) -> None:
    rain_shelter.shelter_for(CLEAR)

    assert choices.offered == []


def test_does_not_pick_without_a_weather_reading(
    rain_shelter: RainShelter, choices: QueuedChoices
) -> None:
    rain_shelter.shelter_for(None)

    assert choices.offered == []
