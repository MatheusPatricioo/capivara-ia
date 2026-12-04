import threading
import time
from collections.abc import Callable

from src.domain.emergency import Emergencies, Emergency


class EmergencyInbox:
    """Thread-safe door to the emergencies in her world.

    The world server reports from its own thread when an emergency starts or ends, while
    the autonomous loop reads from the main thread. One lock keeps both sides from changing
    the emergencies at the same time.
    """

    def __init__(
        self, emergencies: Emergencies, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._emergencies = emergencies
        self._clock = clock
        self._lock = threading.Lock()

    def start(self, kind: str, description: str) -> bool:
        """Returns True when this emergency was not happening yet."""
        with self._lock:
            return self._emergencies.start(kind, description, self._clock())

    def end(self, kind: str) -> Emergency | None:
        """Returns the emergency that ended, or None when it was not happening."""
        with self._lock:
            return self._emergencies.end(kind)

    def active(self) -> tuple[Emergency, ...]:
        with self._lock:
            return self._emergencies.active
