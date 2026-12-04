from datetime import date

import pytest

from src.domain.reflection import InvalidReflectionError, Reflection, ReflectionSchedule

REFLECTION_DAY = date(2026, 12, 4)


@pytest.fixture
def schedule() -> ReflectionSchedule:
    return ReflectionSchedule(every_discoveries=3)


@pytest.fixture
def saved_file_names() -> list[str]:
    return ["baleias.md", "formigas.md", "lobos.md", "abelhas.md", "golfinhos.md"]


def test_a_reflection_keeps_its_insight_and_sources() -> None:
    reflection = Reflection(
        insight="Animais que vivem em grupo se protegem melhor.",
        based_on=("lobos.md", "abelhas.md"),
        reflected_on=REFLECTION_DAY,
    )

    assert reflection.based_on == ("lobos.md", "abelhas.md")


def test_a_reflection_without_insight_is_refused() -> None:
    with pytest.raises(InvalidReflectionError):
        Reflection(insight="   ", based_on=("lobos.md",), reflected_on=REFLECTION_DAY)


def test_a_reflection_without_sources_is_refused() -> None:
    with pytest.raises(InvalidReflectionError):
        Reflection(insight="Grupos protegem.", based_on=(), reflected_on=REFLECTION_DAY)


def test_a_schedule_of_zero_discoveries_is_refused() -> None:
    with pytest.raises(InvalidReflectionError):
        ReflectionSchedule(every_discoveries=0)


def test_it_reflects_on_the_discoveries_saved_after_the_last_one_considered(
    schedule: ReflectionSchedule, saved_file_names: list[str]
) -> None:
    to_reflect_on = schedule.discoveries_to_reflect_on(saved_file_names, "formigas.md")

    assert to_reflect_on == ["lobos.md", "abelhas.md", "golfinhos.md"]


def test_it_waits_while_there_are_too_few_new_discoveries(
    schedule: ReflectionSchedule, saved_file_names: list[str]
) -> None:
    assert schedule.discoveries_to_reflect_on(saved_file_names, "lobos.md") == []


def test_every_discovery_is_new_when_she_never_reflected(
    schedule: ReflectionSchedule, saved_file_names: list[str]
) -> None:
    assert schedule.discoveries_to_reflect_on(saved_file_names, None) == saved_file_names


def test_every_discovery_is_new_when_the_last_one_considered_is_gone(
    schedule: ReflectionSchedule, saved_file_names: list[str]
) -> None:
    to_reflect_on = schedule.discoveries_to_reflect_on(saved_file_names, "apagada.md")

    assert to_reflect_on == saved_file_names
