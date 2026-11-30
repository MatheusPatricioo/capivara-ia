import random
import threading
import time
from collections.abc import Callable

from src.domain.world_clock import DayPhase, WorldTime

NOT_WOKEN = float("-inf")


class NightOwl:
    """Whether she stays up tonight instead of sleeping.

    The choice is made once per night, when night falls (or at the first look, if the
    brain starts at night), so she does not flip between asleep and awake every few
    seconds: with chance 0.25, about one night in four she is not sleepy; with 1.0 she
    stays up every night (to record at night), with 0.0 she always sleeps.

    Her creator can also wake her up (wake_up): then she stays up for woken_seconds after
    the last time he did, even on a night she chose to sleep.

    The sky thread asks stays_up and the chat thread calls wake_up; a lock keeps them apart.
    """

    def __init__(
        self,
        chance: float,
        woken_seconds: float,
        roll: Callable[[], float] = random.random,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        if not 0.0 <= chance <= 1.0:
            raise ValueError(f"chance must be between 0 and 1, got {chance}")
        self._chance = chance
        self._woken_seconds = woken_seconds
        self._roll = roll
        self._clock = clock
        self._last_phase: DayPhase | None = None
        self._chose_to_stay_up = False
        self._woken_until = NOT_WOKEN
        self._lock = threading.Lock()

    def stays_up(self, world_time: WorldTime) -> bool:
        with self._lock:
            phase = world_time.phase
            if phase is DayPhase.NIGHT and self._last_phase is not DayPhase.NIGHT:
                self._chose_to_stay_up = self._roll() < self._chance
            self._last_phase = phase
            return self._chose_to_stay_up or self._clock() < self._woken_until

    def wake_up(self) -> None:
        with self._lock:
            self._woken_until = self._clock() + self._woken_seconds
