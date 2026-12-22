"""Who perceives what: the backend decides, not the agents and not Godot.

- Day and night reach everyone.
- Speech is heard only in the same place as the speaker.
- Everything else is seen from the same place or a neighbouring one.
The agent that caused an event always knows of it.
"""

from collections.abc import Mapping

from src.domain.society.garden_map import within_sight
from src.domain.society.world_event import EventKind, WorldEvent

EVERYONE = frozenset({EventKind.DAY_STARTED, EventKind.NIGHT_FELL})
SAME_PLACE_ONLY = frozenset({EventKind.HEARD_SPEECH})

IMPORTANCE = {
    EventKind.PREDATOR_APPEARED: 0.9,
    EventKind.PREDATOR_APPROACHED: 0.9,
    EventKind.CROSSING_ATTEMPT: 0.8,
    EventKind.CUB_WANDERED: 0.8,
    EventKind.FENCE_OPENED: 0.8,
    EventKind.FENCE_CLOSED: 0.6,
    EventKind.HEARD_SPEECH: 0.6,
    EventKind.ACTION_BLOCKED: 0.6,
    EventKind.NIGHT_FELL: 0.4,
    EventKind.PREDATOR_LEFT: 0.5,
}
DEFAULT_IMPORTANCE = 0.3


def perceivers(event: WorldEvent, positions: Mapping[str, str]) -> list[str]:
    """The agents that perceive the event, in a stable order."""
    return sorted(agent for agent, place in positions.items() if _perceives(agent, place, event))


def importance_of(event: WorldEvent) -> float:
    return IMPORTANCE.get(event.kind, DEFAULT_IMPORTANCE)


def _perceives(agent: str, place: str, event: WorldEvent) -> bool:
    if agent == event.origin or event.kind in EVERYONE:
        return True
    if event.kind in SAME_PLACE_ONLY:
        return place == event.place
    return within_sight(place, event.place)
