import logging

import pytest

from src.domain.problem_solving import WorldResource
from src.infrastructure.latest_world_inventory import LatestWorldInventory
from src.infrastructure.world_event_router import WorldEventRouter
from src.infrastructure.world_messages import (
    InventoryThing,
    NoticedMessage,
    WorldInventoryMessage,
)

POND = InventoryThing(thing="pond", meets=["thirst", "cooling_off"])
EMPTY_FOOD_BOWL = InventoryThing(thing="food_bowl", meets=["hunger"], available=False)
INVENTORY = WorldInventoryMessage(things=[POND, EMPTY_FOOD_BOWL])


@pytest.fixture
def inventory() -> LatestWorldInventory:
    return LatestWorldInventory()


@pytest.fixture
def router() -> WorldEventRouter:
    return WorldEventRouter(on_noticed=lambda event: None)


def test_is_empty_before_the_world_sends_anything(inventory: LatestWorldInventory) -> None:
    assert inventory.resources() == []


def test_keeps_each_thing_as_a_resource_with_its_needs(inventory: LatestWorldInventory) -> None:
    inventory.update(INVENTORY)

    assert inventory.resources() == [
        WorldResource(thing_id="pond", meets=frozenset({"thirst", "cooling_off"})),
        WorldResource(thing_id="food_bowl", meets=frozenset({"hunger"}), is_available=False),
    ]


def test_a_new_inventory_replaces_the_old_one(inventory: LatestWorldInventory) -> None:
    inventory.update(INVENTORY)

    inventory.update(WorldInventoryMessage(things=[EMPTY_FOOD_BOWL]))

    assert [resource.thing_id for resource in inventory.resources()] == ["food_bowl"]


def test_skips_a_thing_with_an_invalid_id_and_keeps_the_rest(
    inventory: LatestWorldInventory, caplog: pytest.LogCaptureFixture
) -> None:
    broken = InventoryThing(thing="Big Pond", meets=["thirst"])

    with caplog.at_level(logging.WARNING):
        inventory.update(WorldInventoryMessage(things=[broken, POND]))

    assert [resource.thing_id for resource in inventory.resources()] == ["pond"]
    assert "Skipping a thing" in caplog.text


def test_a_reader_cannot_change_the_kept_inventory(inventory: LatestWorldInventory) -> None:
    inventory.update(INVENTORY)

    inventory.resources().clear()

    assert len(inventory.resources()) == 2


def test_the_router_hands_the_inventory_to_the_registered_handler(
    router: WorldEventRouter, inventory: LatestWorldInventory
) -> None:
    router.when_inventory_received(inventory.update)

    router.route(INVENTORY)

    assert len(inventory.resources()) == 2


def test_the_router_warns_when_nobody_keeps_the_inventory(
    router: WorldEventRouter, caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING):
        router.route(INVENTORY)

    assert "nobody keeps it" in caplog.text


def test_other_events_do_not_reach_the_inventory(
    router: WorldEventRouter, inventory: LatestWorldInventory
) -> None:
    router.when_inventory_received(inventory.update)

    router.route(NoticedMessage(thing="pond", description="um lago"))

    assert inventory.resources() == []
