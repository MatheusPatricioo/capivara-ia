from src.domain.society.garden_map import FENCE, FOREST, GARDEN, PASSAGE
from src.domain.society.perception import perceivers
from src.domain.society.sim_time import SimTime
from src.domain.society.world_event import EventKind, WorldEvent

NIGHT = SimTime(1, 20 * 60)
POSITIONS = {"mae": FENCE, "filhote": GARDEN, "eva": FENCE, "predador": FOREST}


def event(kind: EventKind, place: str, origin: str = "world") -> WorldEvent:
    return WorldEvent("ev1", kind, origin, place, NIGHT, "algo aconteceu")


def test_only_who_is_near_sees_the_predator_appear() -> None:
    appeared = event(EventKind.PREDATOR_APPEARED, PASSAGE, origin="predador")

    assert perceivers(appeared, POSITIONS) == ["eva", "mae", "predador"]


def test_speech_is_heard_only_in_the_same_place() -> None:
    spoke = event(EventKind.HEARD_SPEECH, FENCE, origin="eva")

    assert perceivers(spoke, POSITIONS) == ["eva", "mae"]


def test_night_reaches_everyone() -> None:
    assert perceivers(event(EventKind.NIGHT_FELL, GARDEN), POSITIONS) == [
        "eva",
        "filhote",
        "mae",
        "predador",
    ]


def test_the_garden_sees_the_fence_open() -> None:
    assert "filhote" in perceivers(event(EventKind.FENCE_OPENED, FENCE, "creator"), POSITIONS)
