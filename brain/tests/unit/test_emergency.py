import pytest

from src.domain.emergency import Emergencies, Emergency, skill_for

NOW = 1000.0
LATER = 1030.0
FIRE_DESCRIPTION = "o canteiro de flores está pegando fogo"


@pytest.fixture
def emergencies() -> Emergencies:
    return Emergencies()


@pytest.fixture
def emergencies_with_fire(emergencies: Emergencies) -> Emergencies:
    emergencies.start("flower_fire", FIRE_DESCRIPTION, NOW)
    return emergencies


def test_starts_with_nothing_happening(emergencies: Emergencies) -> None:
    assert emergencies.active == ()


def test_a_new_emergency_starts(emergencies: Emergencies) -> None:
    assert emergencies.start("flower_fire", FIRE_DESCRIPTION, NOW) is True
    assert emergencies.active == (Emergency("flower_fire", FIRE_DESCRIPTION, NOW),)


def test_an_emergency_already_happening_does_not_start_again(
    emergencies_with_fire: Emergencies,
) -> None:
    assert emergencies_with_fire.start("flower_fire", "outro aviso", LATER) is False


def test_a_repeated_report_keeps_the_first_one(emergencies_with_fire: Emergencies) -> None:
    emergencies_with_fire.start("flower_fire", "outro aviso", LATER)

    assert emergencies_with_fire.active == (Emergency("flower_fire", FIRE_DESCRIPTION, NOW),)


def test_lists_the_oldest_emergency_first(emergencies_with_fire: Emergencies) -> None:
    emergencies_with_fire.start("flood", "o laguinho transbordou", LATER)

    active_kinds = [emergency.kind for emergency in emergencies_with_fire.active]
    assert active_kinds == ["flower_fire", "flood"]


def test_tells_an_emergency_is_happening(emergencies_with_fire: Emergencies) -> None:
    assert emergencies_with_fire.is_happening("flower_fire") is True


def test_tells_an_emergency_is_not_happening(emergencies: Emergencies) -> None:
    assert emergencies.is_happening("flower_fire") is False


def test_ending_an_emergency_returns_it(emergencies_with_fire: Emergencies) -> None:
    ended = emergencies_with_fire.end("flower_fire")

    assert ended == Emergency("flower_fire", FIRE_DESCRIPTION, NOW)
    assert emergencies_with_fire.active == ()


def test_ending_an_emergency_that_is_not_happening_returns_none(
    emergencies: Emergencies,
) -> None:
    assert emergencies.end("flower_fire") is None


def test_an_ended_emergency_can_start_again(emergencies_with_fire: Emergencies) -> None:
    emergencies_with_fire.end("flower_fire")

    assert emergencies_with_fire.start("flower_fire", FIRE_DESCRIPTION, LATER) is True


def test_the_fire_needs_the_skill_of_putting_out_fire() -> None:
    assert skill_for("flower_fire") == "put_out_fire"


def test_an_unknown_emergency_needs_no_skill() -> None:
    assert skill_for("meteor_shower") is None
