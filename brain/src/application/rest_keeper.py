import logging
import threading
from collections.abc import Callable

from src.application.world_sky import SkyView
from src.domain.body import Body, Place
from src.domain.rest import Rest, rest_for

logger = logging.getLogger(__name__)


def _ignore_rest(rest: Rest) -> None:
    pass


class RestKeeper:
    """Her rest right now (awake, asleep or sheltering), from the sky of her world.

    The sky broadcaster calls update every few seconds from its own thread; the loop (no
    cycles while she sleeps), the body (no going out while home) and her sense of the
    moment read it. on_change runs once with the first state and then on every change.
    Before the first update she counts as awake, as before this existed.
    """

    def __init__(self, on_change: Callable[[Rest], None] = _ignore_rest) -> None:
        self._on_change = on_change
        self._current: Rest | None = None
        self._lock = threading.Lock()

    def update(self, view: SkyView) -> None:
        rest = rest_for(view.world_time, view.weather)
        with self._lock:
            if rest == self._current:
                return
            self._current = rest
        logger.info("Her rest is now: %s", rest)
        self._on_change(rest)

    def now(self) -> Rest:
        with self._lock:
            return self._current if self._current is not None else Rest.AWAKE

    def is_asleep(self) -> bool:
        return self.now() is Rest.SLEEPING


class HomeboundBody:
    """Her body, kept at home while she rests: an order to go somewhere else is dropped
    (and logged) unless she is out living her day. Going home is always allowed."""

    def __init__(self, body: Body, rest: Callable[[], Rest]) -> None:
        self._body = body
        self._rest = rest

    def go_to(self, place: Place) -> None:
        rest = self._rest()
        if rest is not Rest.AWAKE and place is not Place.DOG_HOUSE:
            logger.info("Staying home (%s) instead of going to %s", rest, place)
            return
        self._body.go_to(place)
