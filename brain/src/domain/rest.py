"""Whether she is out living her day or resting: usually asleep at night (some nights she
stays up), and sheltered somewhere when it rains while she is up."""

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
    """Rain while she is up: she stays inside her house, pensive."""
    AT_WINDOW = "at_window"
    """Rain while she is up: she watches it from the window of her house."""
    IN_GAZEBO = "in_gazebo"
    """Rain while she is up: she sits in the gazebo, watching it fall around her."""

    @property
    def lets_her_out(self) -> bool:
        return self in (Rest.AWAKE, Rest.NIGHT_OWL)


class Shelter(StrEnum):
    """Where she waits for the rain to pass."""

    HOUSE = "house"
    WINDOW = "window"
    GAZEBO = "gazebo"


SHELTER_RESTS = {
    Shelter.HOUSE: Rest.SHELTERING,
    Shelter.WINDOW: Rest.AT_WINDOW,
    Shelter.GAZEBO: Rest.IN_GAZEBO,
}


def rest_for(
    world_time: WorldTime,
    weather: Weather | None,
    stays_up: bool = False,
    shelter: Shelter = Shelter.HOUSE,
) -> Rest:
    """stays_up only matters at night and shelter only in the rain. Rain keeps her in her
    shelter whenever she is up; on a rainy night when she is not staying up, she is simply
    asleep."""
    is_night = world_time.phase is DayPhase.NIGHT
    if is_night and not stays_up:
        return Rest.SLEEPING
    if weather is not None and weather.is_raining:
        return SHELTER_RESTS[shelter]
    if is_night:
        return Rest.NIGHT_OWL
    return Rest.AWAKE
