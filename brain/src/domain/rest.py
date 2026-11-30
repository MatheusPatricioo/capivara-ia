"""Whether she is out living her day or resting at home: usually asleep at night (some
nights she stays up), sheltered from the rain otherwise."""

from enum import StrEnum

from src.domain.weather import Weather
from src.domain.world_clock import DayPhase, WorldTime


class Rest(StrEnum):
    AWAKE = "awake"
    """Out and about: she researches, draws, walks to the pond."""
    NIGHT_OWL = "night_owl"
    """Night, but she is not sleepy: out and about like by day, under the stars."""
    SLEEPING = "sleeping"
    """Night: she sleeps in her house and her own thoughts pause until morning."""
    SHELTERING = "sheltering"
    """Rain while she is up: she stays home, pensive, thinking without going out."""

    @property
    def lets_her_out(self) -> bool:
        return self in (Rest.AWAKE, Rest.NIGHT_OWL)


def rest_for(world_time: WorldTime, weather: Weather | None, stays_up: bool = False) -> Rest:
    """stays_up only matters at night. Rain keeps her home whenever she is up; on a rainy
    night when she is not staying up, she is simply asleep."""
    is_night = world_time.phase is DayPhase.NIGHT
    if is_night and not stays_up:
        return Rest.SLEEPING
    if weather is not None and weather.is_raining:
        return Rest.SHELTERING
    if is_night:
        return Rest.NIGHT_OWL
    return Rest.AWAKE
