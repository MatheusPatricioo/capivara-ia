"""Whether she is out living her day or resting at home: asleep at night, sheltered from
the rain during the day."""

from enum import StrEnum

from src.domain.weather import Weather
from src.domain.world_clock import DayPhase, WorldTime


class Rest(StrEnum):
    AWAKE = "awake"
    """Out and about: she researches, draws, walks to the pond."""
    SLEEPING = "sleeping"
    """Night: she sleeps in her house and her own thoughts pause until morning."""
    SHELTERING = "sheltering"
    """Rain during the day: she stays home, pensive, thinking without going out."""


def rest_for(world_time: WorldTime, weather: Weather | None) -> Rest:
    """Night comes first: on a rainy night she is simply asleep."""
    if world_time.phase is DayPhase.NIGHT:
        return Rest.SLEEPING
    if weather is not None and weather.is_raining:
        return Rest.SHELTERING
    return Rest.AWAKE
