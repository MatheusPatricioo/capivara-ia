"""The places of the garden and which ones can be seen from each other.

The garden is safe; the fence gate separates it from the passage, which leads to the
forest and the apple tree. The garden stays visible behind the fence.
"""

GARDEN = "jardim"
FENCE = "cerca"
PASSAGE = "passagem"
FOREST = "floresta"
APPLE_TREE = "macieira"

OUTSIDE = frozenset({PASSAGE, FOREST, APPLE_TREE})

_NEIGHBOURS: dict[str, frozenset[str]] = {
    GARDEN: frozenset({FENCE}),
    FENCE: frozenset({GARDEN, PASSAGE}),
    PASSAGE: frozenset({FENCE, FOREST}),
    FOREST: frozenset({PASSAGE, APPLE_TREE}),
    APPLE_TREE: frozenset({FOREST}),
}


def neighbours(place: str) -> frozenset[str]:
    return _NEIGHBOURS.get(place, frozenset())


def within_sight(observer_place: str, event_place: str) -> bool:
    """Same place or a neighbouring one."""
    return observer_place == event_place or event_place in neighbours(observer_place)
