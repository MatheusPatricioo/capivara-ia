from dataclasses import replace

import pytest

from src.domain.problem_solving import (
    MAX_DESCRIPTION_LENGTH,
    InvalidProblemError,
    Problem,
    WorldResource,
    find_resource_for,
)

THIRST = Problem(need="thirst", description="Estou com sede depois de andar tanto")
POND = WorldResource(thing_id="pond", meets=frozenset({"thirst", "cooling_off"}))
FOOD_BOWL = WorldResource(thing_id="food_bowl", meets=frozenset({"hunger"}))


@pytest.fixture
def world_resources() -> list[WorldResource]:
    return [FOOD_BOWL, POND]


def test_finds_the_resource_that_meets_the_need(world_resources: list[WorldResource]) -> None:
    assert find_resource_for(THIRST, world_resources) == POND


def test_finds_nothing_when_no_resource_meets_the_need(
    world_resources: list[WorldResource],
) -> None:
    cold = Problem(need="warmth", description="Estou com frio e a noite está chegando")

    assert find_resource_for(cold, world_resources) is None


def test_finds_nothing_in_an_empty_world() -> None:
    assert find_resource_for(THIRST, []) is None


def test_skips_a_resource_that_is_unavailable_for_now() -> None:
    dry_pond = replace(POND, is_available=False)

    assert find_resource_for(THIRST, [dry_pond]) is None


def test_picks_the_first_available_resource_when_several_meet_the_need() -> None:
    dry_pond = replace(POND, is_available=False)
    water_bowl = WorldResource(thing_id="water_bowl", meets=frozenset({"thirst"}))
    rain_barrel = WorldResource(thing_id="rain_barrel", meets=frozenset({"thirst"}))

    assert find_resource_for(THIRST, [dry_pond, water_bowl, rain_barrel]) == water_bowl


def test_rejects_a_problem_with_an_invalid_need_id() -> None:
    with pytest.raises(InvalidProblemError, match="not a valid need id"):
        replace(THIRST, need="Sede Forte")


def test_rejects_a_problem_with_a_blank_description() -> None:
    with pytest.raises(InvalidProblemError, match="needs a description"):
        replace(THIRST, description="  ")


def test_rejects_a_problem_description_longer_than_a_sentence() -> None:
    with pytest.raises(InvalidProblemError, match="must fit in"):
        replace(THIRST, description="a" * (MAX_DESCRIPTION_LENGTH + 1))


def test_rejects_a_resource_with_an_invalid_thing_id() -> None:
    with pytest.raises(InvalidProblemError, match="not a valid world thing id"):
        replace(POND, thing_id="Big Pond")


def test_rejects_a_resource_that_meets_no_need() -> None:
    with pytest.raises(InvalidProblemError, match="must meet some need"):
        replace(POND, meets=frozenset())


def test_rejects_a_resource_with_an_invalid_need_id() -> None:
    with pytest.raises(InvalidProblemError, match="not a valid need id"):
        replace(POND, meets=frozenset({"thirst", "Cooling Off"}))
