"""The garden society driven by a live world: each event the world reports goes through
the social loop, one at a time, and a new simulated day wakes everyone up first.

The world may send events from several connections at once, so a lock keeps the loop
handling exactly one event at a time. After each event, every listener gets the new state
(to save it, to tell the world the clock), still inside the lock, so none sees half of it.
"""

import threading
from collections.abc import Callable, Sequence

from src.application.society.snapshot import SocietySnapshot
from src.application.society.social_loop import SocialLoop
from src.domain.society.world_event import EventKind, WorldEvent
from src.domain.society.world_rules import Verdict

StateListener = Callable[[SocietySnapshot], None]


class SocietyWorldSession:
    def __init__(self, loop: SocialLoop, on_change: Sequence[StateListener] = ()) -> None:
        self._loop = loop
        self._on_change = on_change
        self._lock = threading.Lock()
        self._day = loop.clock.day

    def receive(self, event: WorldEvent) -> list[Verdict]:
        with self._lock:
            new_day = event.kind is EventKind.DAY_STARTED and event.at.day > self._day
            self._day = max(self._day, event.at.day)
            verdicts = self._loop.new_day(event) if new_day else self._loop.handle(event)
            snapshot = self._loop.snapshot()
            for listener in self._on_change:
                listener(snapshot)
            return verdicts
