import threading
import time
from collections.abc import Callable

from src.domain.emergency import Emergencies, Emergency


class EmergencyInbox:
    """Thread-safe door to the emergencies in her world.

    The world server reports from its own thread when an emergency starts or ends, while
    the autonomous loop reads from the main thread. One lock keeps both sides from changing
    the emergencies at the same time.

    It is also the loop's pause between cycles (wait): a new emergency ends the pause at
    once, and while one is happening the pause lasts at most urgent_interval_seconds.
    """

    def __init__(
        self,
        emergencies: Emergencies,
        clock: Callable[[], float] = time.monotonic,
        urgent_interval_seconds: float = 5.0,
    ) -> None:
        self._emergencies = emergencies
        self._clock = clock
        self._urgent_interval_seconds = urgent_interval_seconds
        self._lock = threading.Lock()
        self._news = threading.Event()

    def start(self, kind: str, description: str) -> bool:
        """Returns True when this emergency was not happening yet."""
        with self._lock:
            is_new = self._emergencies.start(kind, description, self._clock())
        if is_new:
            self._news.set()
        return is_new

    def end(self, kind: str) -> Emergency | None:
        """Returns the emergency that ended, or None when it was not happening."""
        with self._lock:
            return self._emergencies.end(kind)

    def active(self) -> tuple[Emergency, ...]:
        with self._lock:
            return self._emergencies.active

    def wait(self, seconds: float) -> None:
        """Pauses up to seconds, shorter while an emergency happens; a new emergency (even
        one that started during the last cycle) ends the pause at once."""
        if self.active():
            seconds = min(seconds, self._urgent_interval_seconds)
        deadline = time.monotonic() + seconds
        # Event.wait can wake a few milliseconds early on Windows; wait out the rest.
        while not self._news.wait(max(0.0, deadline - time.monotonic())):
            if time.monotonic() >= deadline:
                break
        self._news.clear()
