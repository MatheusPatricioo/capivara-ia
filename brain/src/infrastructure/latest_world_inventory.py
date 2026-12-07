import logging
import threading

from src.domain.problem_solving import InvalidProblemError, WorldResource
from src.infrastructure.world_messages import InventoryThing, WorldInventoryMessage

logger = logging.getLogger(__name__)


class LatestWorldInventory:
    """WorldInventory adapter: keeps the last inventory the world sent (empty until then).

    The world server writes it from its own thread while her loop reads it, so the list is
    swapped whole under a lock and every reader gets its own copy.
    """

    def __init__(self) -> None:
        self._resources: list[WorldResource] = []
        self._lock = threading.Lock()

    def update(self, inventory: WorldInventoryMessage) -> None:
        """A thing with an invalid id is skipped with a warning: the rest still counts."""
        resources = [
            resource
            for thing in inventory.things
            if (resource := _resource_from(thing)) is not None
        ]
        with self._lock:
            self._resources = resources
        logger.info("World inventory: %d things she can use", len(resources))

    def resources(self) -> list[WorldResource]:
        with self._lock:
            return list(self._resources)


def _resource_from(thing: InventoryThing) -> WorldResource | None:
    try:
        return WorldResource(
            thing_id=thing.thing, meets=frozenset(thing.meets), is_available=thing.available
        )
    except InvalidProblemError as error:
        logger.warning("Skipping a thing of the world inventory: %s", error)
        return None
