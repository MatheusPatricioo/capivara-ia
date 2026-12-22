"""Spatial memory: each agent knows only the places, things, routes and sightings it
perceived itself."""

import pytest

from src.domain.society.garden_map import FENCE, GARDEN, LAKE_SHORE, PASSAGE, SHELTER
from src.domain.society.sim_time import SimTime
from src.domain.society.spatial import Sighting, SpatialMemory


@pytest.fixture
def at_the_garden() -> SpatialMemory:
    memory = SpatialMemory("filhote")
    memory.arrive(GARDEN)
    return memory


def test_arriving_somewhere_new_teaches_the_place_its_things_and_its_routes() -> None:
    memory = SpatialMemory("filhote")

    learned = memory.arrive(LAKE_SHORE)

    assert learned == [
        "lugar margem_do_lago",
        "em margem_do_lago tem agua",
        "caminho dentro_do_lago-margem_do_lago",
        "caminho jardim-margem_do_lago",
    ]


def test_arriving_again_teaches_nothing_new(at_the_garden: SpatialMemory) -> None:
    assert at_the_garden.arrive(GARDEN) == []


def test_a_known_way_goes_place_by_place(at_the_garden: SpatialMemory) -> None:
    at_the_garden.arrive(FENCE)

    assert at_the_garden.way(LAKE_SHORE, PASSAGE) == [LAKE_SHORE, GARDEN, FENCE, PASSAGE]


def test_there_is_no_way_to_a_place_whose_routes_it_never_saw(
    at_the_garden: SpatialMemory,
) -> None:
    assert at_the_garden.way(SHELTER, "macieira") is None


def test_the_usual_place_is_where_someone_was_seen_most(at_the_garden: SpatialMemory) -> None:
    at_the_garden.see("mae", GARDEN, SimTime(1, 400))
    at_the_garden.see("mae", FENCE, SimTime(1, 500))
    at_the_garden.see("mae", GARDEN, SimTime(1, 600))

    assert at_the_garden.usual_place("mae") == GARDEN
    assert at_the_garden.last_seen("mae") == Sighting("mae", GARDEN, SimTime(1, 600))


def test_nobody_it_never_saw_has_a_usual_place(at_the_garden: SpatialMemory) -> None:
    assert at_the_garden.usual_place("predador") is None


def test_it_does_not_record_sightings_of_itself(at_the_garden: SpatialMemory) -> None:
    at_the_garden.see("filhote", GARDEN, SimTime(1, 400))

    assert at_the_garden.sightings == []
