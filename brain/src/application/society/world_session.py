"""The garden society driven by a live world: each event the world reports goes through
the social loop, one at a time, and a new simulated day wakes everyone up first.

The world may send events from several connections at once, so a lock keeps the loop
handling exactly one event at a time.
"""

import threading

from src.application.society.social_loop import SocialLoop
from src.domain.society.world_event import EventKind, WorldEvent
from src.domain.society.world_rules import Verdict


class SocietyWorldSession:
    def __init__(self, loop: SocialLoop) -> None:
        self._loop = loop
        self._lock = threading.Lock()
        self._day = 1

    def receive(self, event: WorldEvent) -> list[Verdict]:
        with self._lock:
            new_day = event.kind is EventKind.DAY_STARTED and event.at.day > self._day
            self._day = max(self._day, event.at.day)
            return self._loop.new_day(event) if new_day else self._loop.handle(event)
