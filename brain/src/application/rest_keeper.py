import logging
import threading
from collections.abc import Callable

from src.application.night_owl import NightOwl
from src.application.rain_shelter import RainShelter
from src.application.world_sky import SkyView
from src.domain.body import Body, Place
from src.domain.problem_solving import ResourceUser, WorldResource
from src.domain.rest import Rest, Shelter, rest_for

logger = logging.getLogger(__name__)


def _ignore_rest(rest: Rest) -> None:
    pass


class RestKeeper:
    """Her rest right now (awake, up at night, asleep or in a rain shelter), from the sky
    of her world.

    The sky broadcaster calls update every few seconds from its own thread; the loop (no
    cycles while she sleeps), the body (no going out while home) and her sense of the
    moment read it. on_change runs once with the first state and then on every change.
    Before the first update she counts as awake, as before this existed.

    Without a night owl she sleeps every night. With one, some nights she stays up, and
    wake_up (her creator talking to her) gets her up at once, without waiting for the
    next sky. Without a rain shelter she waits for the rain inside the house; with one,
    each rain she picks the house, its window or the gazebo.
    """

    def __init__(
        self,
        on_change: Callable[[Rest], None] = _ignore_rest,
        night_owl: NightOwl | None = None,
        rain_shelter: RainShelter | None = None,
    ) -> None:
        self._on_change = on_change
        self._night_owl = night_owl
        self._rain_shelter = rain_shelter
        self._current: Rest | None = None
        self._last_view: SkyView | None = None
        self._lock = threading.Lock()

    def update(self, view: SkyView) -> None:
        with self._lock:
            self._last_view = view
        self._settle(view)

    def wake_up(self) -> None:
        if self._night_owl is None:
            return
        self._night_owl.wake_up()
        with self._lock:
            view = self._last_view
        if view is not None:
            self._settle(view)

    def now(self) -> Rest:
        with self._lock:
            return self._current if self._current is not None else Rest.AWAKE

    def is_asleep(self) -> bool:
        return self.now() is Rest.SLEEPING

    def _settle(self, view: SkyView) -> None:
        rest = rest_for(view.world_time, view.weather, self._stays_up(view), self._shelter(view))
        with self._lock:
            if rest == self._current:
                return
            self._current = rest
        logger.info("Her rest is now: %s", rest)
        self._on_change(rest)

    def _stays_up(self, view: SkyView) -> bool:
        if self._night_owl is None:
            return False
        return self._night_owl.stays_up(view.world_time)

    def _shelter(self, view: SkyView) -> Shelter:
        if self._rain_shelter is None:
            return Shelter.HOUSE
        return self._rain_shelter.shelter_for(view.weather)


class HomeboundBody:
    """Her body, kept at home while she rests: an order to go somewhere else is dropped
    (and logged) unless she is out living her day (or night). Going home is always
    allowed."""

    def __init__(self, body: Body, rest: Callable[[], Rest]) -> None:
        self._body = body
        self._rest = rest

    def go_to(self, place: Place) -> None:
        rest = self._rest()
        if not rest.lets_her_out and place is not Place.DOG_HOUSE:
            logger.info("Staying home (%s) instead of going to %s", rest, place)
            return
        self._body.go_to(place)


class HomeboundResourceUser:
    """The same rule as HomeboundBody for the things she uses to solve a problem: while she
    rests, the order is dropped (and logged) instead of taking her out of the house."""

    def __init__(self, resource_user: ResourceUser, rest: Callable[[], Rest]) -> None:
        self._resource_user = resource_user
        self._rest = rest

    def use(self, resource: WorldResource) -> None:
        rest = self._rest()
        if not rest.lets_her_out:
            logger.info("Staying home (%s) instead of using %s", rest, resource.thing_id)
            return
        self._resource_user.use(resource)
