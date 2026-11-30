import random
import threading
from collections.abc import Callable, Sequence

from src.domain.rest import Shelter
from src.domain.weather import Weather

SHELTERS: tuple[Shelter, ...] = tuple(Shelter)


class RainShelter:
    """Where she waits for this rain to pass: inside the house, at its window or in the
    gazebo.

    The choice is made once per rain, when it starts (or at the first look, if the brain
    starts while it rains), so she does not hop between shelters every few seconds. The
    same shelter lasts until the rain stops, even across nightfall.
    """

    def __init__(self, choose: Callable[[Sequence[Shelter]], Shelter] = random.choice) -> None:
        self._choose = choose
        self._was_raining = False
        self._shelter = Shelter.HOUSE
        self._lock = threading.Lock()

    def shelter_for(self, weather: Weather | None) -> Shelter:
        is_raining = weather is not None and weather.is_raining
        with self._lock:
            if is_raining and not self._was_raining:
                self._shelter = self._choose(SHELTERS)
            self._was_raining = is_raining
            return self._shelter
