from datetime import time

import pytest

from src.application.night_owl import NightOwl
from src.application.rain_shelter import RainShelter
from src.application.rest_keeper import HomeboundBody, HomeboundResourceUser, RestKeeper
from src.application.world_sky import SkyView
from src.domain.body import Place
from src.domain.problem_solving import WorldResource
from src.domain.rest import Rest, Shelter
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
def sleepy_keeper(changes: list[Rest]) -> RestKeeper:
    """A night owl that never chooses to stay up: only being woken gets her up."""
    night_owl = NightOwl(chance=0.0, woken_seconds=1800.0)
    return RestKeeper(on_change=changes.append, night_owl=night_owl)


@pytest.fixture
def owl_keeper(changes: list[Rest]) -> RestKeeper:
    return RestKeeper(on_change=changes.append, night_owl=NightOwl(1.0, woken_seconds=1800.0))


@pytest.fixture
def gazebo_keeper(changes: list[Rest]) -> RestKeeper:
    """A rain shelter that always picks the gazebo."""
    rain_shelter = RainShelter(choose=lambda shelters: Shelter.GAZEBO)
    return RestKeeper(on_change=changes.append, rain_shelter=rain_shelter)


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


def test_on_a_night_she_stays_up_she_is_a_night_owl(owl_keeper: RestKeeper) -> None:
    owl_keeper.update(sky_at(23))

    assert owl_keeper.now() is Rest.NIGHT_OWL


def test_waking_her_up_gets_her_up_at_once(sleepy_keeper: RestKeeper, changes: list[Rest]) -> None:
    sleepy_keeper.update(sky_at(23))
    sleepy_keeper.wake_up()

    assert changes == [Rest.SLEEPING, Rest.NIGHT_OWL]


def test_waking_her_up_before_the_first_sky_tells_nothing(
    sleepy_keeper: RestKeeper, changes: list[Rest]
) -> None:
    sleepy_keeper.wake_up()

    assert changes == []


def test_without_a_night_owl_waking_her_up_keeps_her_asleep(keeper: RestKeeper) -> None:
    keeper.update(sky_at(23))
    keeper.wake_up()

    assert keeper.is_asleep()


def test_in_the_rain_she_goes_to_the_shelter_she_chose(gazebo_keeper: RestKeeper) -> None:
    gazebo_keeper.update(sky_at(12, Sky.RAIN))

    assert gazebo_keeper.now() is Rest.IN_GAZEBO


def test_without_a_rain_shelter_she_waits_inside_the_house(keeper: RestKeeper) -> None:
    keeper.update(sky_at(12, Sky.RAIN))

    assert keeper.now() is Rest.SHELTERING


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


def test_the_body_goes_out_while_she_stays_up_at_night(body: RecordingBody) -> None:
    HomeboundBody(body, lambda: Rest.NIGHT_OWL).go_to(Place.COMPUTER)

    assert body.places == [Place.COMPUTER]


GAZEBO = WorldResource(thing_id="gazebo", meets=frozenset({"shade"}))


class RecordingResourceUser:
    def __init__(self) -> None:
        self.used: list[WorldResource] = []

    def use(self, resource: WorldResource) -> None:
        self.used.append(resource)


@pytest.fixture
def resource_user() -> RecordingResourceUser:
    return RecordingResourceUser()


def test_she_uses_a_resource_while_she_is_awake(resource_user: RecordingResourceUser) -> None:
    HomeboundResourceUser(resource_user, lambda: Rest.AWAKE).use(GAZEBO)

    assert resource_user.used == [GAZEBO]


def test_she_does_not_leave_the_house_to_use_a_resource_while_she_sleeps(
    resource_user: RecordingResourceUser,
) -> None:
    HomeboundResourceUser(resource_user, lambda: Rest.SLEEPING).use(GAZEBO)

    assert resource_user.used == []
