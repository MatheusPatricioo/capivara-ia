from datetime import time

from src.domain.rest import Rest, rest_for
from src.domain.weather import Sky, Weather
from src.domain.world_clock import WorldTime

NOON = WorldTime(time(12, 0))
MIDNIGHT = WorldTime(time(0, 0))


def test_she_is_out_on_a_clear_day() -> None:
    assert rest_for(NOON, Weather(Sky.CLEAR, 24.0)) is Rest.AWAKE


def test_she_sleeps_at_night() -> None:
    assert rest_for(MIDNIGHT, Weather(Sky.CLEAR, 16.0)) is Rest.SLEEPING


def test_she_shelters_from_the_rain_during_the_day() -> None:
    assert rest_for(NOON, Weather(Sky.RAIN, 19.0)) is Rest.SHELTERING


def test_she_shelters_from_a_storm_too() -> None:
    assert rest_for(NOON, Weather(Sky.STORM, 19.0)) is Rest.SHELTERING


def test_on_a_rainy_night_she_is_simply_asleep() -> None:
    assert rest_for(MIDNIGHT, Weather(Sky.RAIN, 15.0)) is Rest.SLEEPING


def test_without_a_weather_reading_the_day_decides() -> None:
    assert rest_for(NOON, None) is Rest.AWAKE


def test_night_starts_at_sunset() -> None:
    assert rest_for(WorldTime(time(18, 0)), None) is Rest.SLEEPING


def test_she_wakes_up_at_sunrise() -> None:
    assert rest_for(WorldTime(time(6, 0)), None) is Rest.AWAKE


def test_she_is_up_at_night_when_she_stays_up() -> None:
    assert rest_for(MIDNIGHT, Weather(Sky.CLEAR, 16.0), stays_up=True) is Rest.NIGHT_OWL


def test_staying_up_changes_nothing_during_the_day() -> None:
    assert rest_for(NOON, Weather(Sky.CLEAR, 24.0), stays_up=True) is Rest.AWAKE


def test_up_on_a_rainy_night_she_shelters() -> None:
    assert rest_for(MIDNIGHT, Weather(Sky.RAIN, 15.0), stays_up=True) is Rest.SHELTERING


def test_being_awake_lets_her_out() -> None:
    assert Rest.AWAKE.lets_her_out


def test_staying_up_at_night_lets_her_out() -> None:
    assert Rest.NIGHT_OWL.lets_her_out


def test_sleeping_keeps_her_home() -> None:
    assert not Rest.SLEEPING.lets_her_out


def test_sheltering_keeps_her_home() -> None:
    assert not Rest.SHELTERING.lets_her_out
