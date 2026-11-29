from datetime import time

import pytest

from src.application.rest_keeper import HomeboundBody, RestKeeper
from src.application.world_sky import SkyView
from src.domain.body import Place
from src.domain.rest import Rest
from src.domain.weather import Sky, Weather
from src.domain.world_clock import WorldTime

DAY_LENGTH_SECONDS = 86400.0


def sky_at(hour: int, sky: Sky = Sky.CLEAR) -> SkyView:
    return SkyView(WorldTime(time(hour, 0)), DAY_LENGTH_SECONDS, Weather(sky, 20.0), 0.5)


class RecordingBody:
    def __init__(self) -> None:
        self.places: list[Place] = []

    def go_to(self, place: Place) -> None:
        self.places.append(place)


@pytest.fixture
def changes() -> list[Rest]:
    return []


@pytest.fixture
def keeper(changes: list[Rest]) -> RestKeeper:
    return RestKeeper(on_change=changes.append)


@pytest.fixture
def body() -> RecordingBody:
    return RecordingBody()


def test_counts_as_awake_before_the_first_sky(keeper: RestKeeper) -> None:
    assert keeper.now() is Rest.AWAKE


def test_tells_the_first_state(keeper: RestKeeper, changes: list[Rest]) -> None:
    keeper.update(sky_at(12))

    assert changes == [Rest.AWAKE]


def test_tells_only_the_changes(keeper: RestKeeper, changes: list[Rest]) -> None:
    keeper.update(sky_at(12))
    keeper.update(sky_at(13))
    keeper.update(sky_at(20))

    assert changes == [Rest.AWAKE, Rest.SLEEPING]


def test_knows_she_is_asleep_at_night(keeper: RestKeeper) -> None:
    keeper.update(sky_at(23))

    assert keeper.is_asleep()


def test_sheltering_from_the_rain_is_not_sleeping(keeper: RestKeeper) -> None:
    keeper.update(sky_at(12, Sky.RAIN))

    assert not keeper.is_asleep()


def test_the_body_goes_out_while_she_is_awake(body: RecordingBody) -> None:
    HomeboundBody(body, lambda: Rest.AWAKE).go_to(Place.COMPUTER)

    assert body.places == [Place.COMPUTER]


def test_the_body_stays_home_while_she_shelters_from_the_rain(body: RecordingBody) -> None:
    HomeboundBody(body, lambda: Rest.SHELTERING).go_to(Place.POND)

    assert body.places == []


def test_the_body_stays_home_while_she_sleeps(body: RecordingBody) -> None:
    HomeboundBody(body, lambda: Rest.SLEEPING).go_to(Place.COMPUTER)

    assert body.places == []


def test_the_body_may_always_go_home(body: RecordingBody) -> None:
    HomeboundBody(body, lambda: Rest.SHELTERING).go_to(Place.DOG_HOUSE)

    assert body.places == [Place.DOG_HOUSE]
