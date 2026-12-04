"""The reflection flow end to end: discoveries saved on disk, the model reflecting on them,
the reflection kept in reflexoes/ and found again by the long-term memory."""

from datetime import date
from pathlib import Path

import pytest

from src.application.reflect_on_discoveries import ReflectOnDiscoveries
from src.application.remembering_reflection_journal import RememberingReflectionJournal
from src.domain.discovery import Discovery
from src.domain.language_model import ChatMessage, StructuredReply
from src.domain.reflection import ReflectionSchedule, is_reflection
from src.infrastructure.markdown_discovery_repository import MarkdownDiscoveryRepository
from src.infrastructure.markdown_reflection_journal import (
    REFLECTIONS_FOLDER_NAME,
    MarkdownReflectionJournal,
)
from tests.fakes.in_memory_discovery_memory import InMemoryDiscoveryMemory, WordCountEmbedder

GROUP_INSIGHT = "Lobos, abelhas e formigas sobrevivem porque vivem em grupo."


class ReflectingModel:
    def complete_json(
        self, messages: list[ChatMessage], schema: dict[str, object]
    ) -> StructuredReply:
        return StructuredReply(
            data={"reflections": [{"insight": GROUP_INSIGHT, "based_on": [1, 2, 3]}]}
        )


def animal_discovery(animal: str, day: int) -> Discovery:
    return Discovery(
        title=f"Os {animal}",
        topic="animais",
        summary=f"Os {animal} trabalham juntos.",
        sources=(f"https://example.com/{animal}",),
        discovered_on=date(2026, 12, day),
    )


@pytest.fixture
def memory() -> InMemoryDiscoveryMemory:
    return InMemoryDiscoveryMemory(WordCountEmbedder(["grupo", "lobos", "trabalham"]))


@pytest.fixture
def reflection(tmp_path: Path, memory: InMemoryDiscoveryMemory) -> ReflectOnDiscoveries:
    discoveries = MarkdownDiscoveryRepository(tmp_path)
    for day, animal in enumerate(["lobos", "abelhas", "formigas"], start=1):
        discoveries.save(animal_discovery(animal, day))
    return ReflectOnDiscoveries(
        archive=discoveries,
        journal=RememberingReflectionJournal(MarkdownReflectionJournal(tmp_path), memory),
        schedule=ReflectionSchedule(every_discoveries=3),
        language_model=ReflectingModel(),
        instructions="Reflect.",
        today=lambda: date(2026, 12, 4),
    )


def test_the_reflection_is_saved_in_its_folder(
    reflection: ReflectOnDiscoveries, tmp_path: Path
) -> None:
    reflection.reflect()

    [saved_file] = (tmp_path / REFLECTIONS_FOLDER_NAME).glob("*.md")
    assert GROUP_INSIGHT in saved_file.read_text(encoding="utf-8")


def test_the_reflection_cites_the_saved_discovery_files(
    reflection: ReflectOnDiscoveries,
) -> None:
    [written] = reflection.reflect()

    assert written.based_on == (
        "2026-12-01-os-lobos.md",
        "2026-12-02-os-abelhas.md",
        "2026-12-03-os-formigas.md",
    )


def test_the_memory_brings_the_reflection_back_marked_as_one(
    reflection: ReflectOnDiscoveries, memory: InMemoryDiscoveryMemory
) -> None:
    reflection.reflect()

    [closest] = memory.recall("vivem em grupo", limit=1)
    assert is_reflection(closest.discovery)


def test_she_does_not_reflect_twice_on_the_same_discoveries(
    reflection: ReflectOnDiscoveries,
) -> None:
    reflection.reflect()

    assert reflection.reflect() == []
