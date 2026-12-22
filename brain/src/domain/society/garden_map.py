"""The places of the garden, what is in each, the routes between them and what can be seen
from where.

The garden is safe. Beside it are the lake (its shore, and inside the water) and the
shelter, with a high branch above it that looks over the garden, the lake and the fence.
The fence gate separates the garden from the passage, which leads to the forest and the
apple tree. The garden stays visible behind the fence.
"""

GARDEN = "jardim"
FENCE = "cerca"
PASSAGE = "passagem"
FOREST = "floresta"
APPLE_TREE = "macieira"
LAKE_SHORE = "margem_do_lago"
IN_THE_LAKE = "dentro_do_lago"
SHELTER = "abrigo"
HIGH_BRANCH = "galho_alto"

OUTSIDE = frozenset({PASSAGE, FOREST, APPLE_TREE})

_NEIGHBOURS: dict[str, frozenset[str]] = {
    GARDEN: frozenset({FENCE, LAKE_SHORE, SHELTER}),
    FENCE: frozenset({GARDEN, PASSAGE}),
    PASSAGE: frozenset({FENCE, FOREST}),
    FOREST: frozenset({PASSAGE, APPLE_TREE}),
    APPLE_TREE: frozenset({FOREST}),
    LAKE_SHORE: frozenset({GARDEN, IN_THE_LAKE}),
    IN_THE_LAKE: frozenset({LAKE_SHORE}),
    SHELTER: frozenset({GARDEN, HIGH_BRANCH}),
    HIGH_BRANCH: frozenset({SHELTER}),
}

_VIEWS: dict[str, frozenset[str]] = {
    HIGH_BRANCH: frozenset({GARDEN, LAKE_SHORE, IN_THE_LAKE, FENCE}),
}
"""Places seen from a place beyond its neighbours."""

OBJECTS: dict[str, tuple[str, ...]] = {
    GARDEN: ("capim",),
    FENCE: ("portao",),
    APPLE_TREE: ("macas",),
    LAKE_SHORE: ("agua",),
    IN_THE_LAKE: ("pedras", "plantas aquaticas"),
    SHELTER: ("toca seca", "palha", "folhas", "comida"),
}
"""What can be found at each place, learned by whoever gets there."""

FOOD = frozenset({"capim", "comida", "macas", "plantas aquaticas"})
"""Things that feed whoever is hungry where they are."""

PLACES = frozenset(_NEIGHBOURS)


def has_food(place: str) -> bool:
    return bool(FOOD & set(OBJECTS.get(place, ())))


def neighbours(place: str) -> frozenset[str]:
    return _NEIGHBOURS.get(place, frozenset())


def distance(start: str, goal: str) -> int | None:
    """Steps between two places by the routes of the garden, or None if unreachable."""
    steps, frontier = {start: 0}, [start]
    for here in frontier:
        if here == goal:
            return steps[here]
        for step in sorted(neighbours(here) - steps.keys()):
            steps[step] = steps[here] + 1
            frontier.append(step)
    return None


def within_sight(observer_place: str, event_place: str) -> bool:
    """Same place, a neighbouring one, or one seen from up high."""
    return (
        observer_place == event_place
        or event_place in neighbours(observer_place)
        or event_place in _VIEWS.get(observer_place, frozenset())
    )
