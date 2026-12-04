from collections.abc import Sequence
from datetime import date

import pytest

from src.application.remembering_reflection_journal import RememberingReflectionJournal
from src.domain.discovery import Discovery
from src.domain.discovery_memory import DiscoveryMemoryError, RememberedDiscovery
from src.domain.reflection import Reflection, is_reflection

GROUP_REFLECTION = Reflection(
    insight="Viver em grupo protege os animais.",
    based_on=("lobos.md", "abelhas.md"),
    reflected_on=date(2026, 12, 4),
)


class FixedNameJournal:
    def __init__(self) -> None:
        self.mark: str | None = None

    def last_considered(self) -> str | None:
        return self.mark

    def save(self, reflections: Sequence[Reflection], considered_up_to: str) -> list[str]:
        self.mark = considered_up_to
        return ["2026-12-04-viver-em-grupo.md" for _ in reflections]


class RecordingMemory:
    def __init__(self) -> None:
        self.remembered: dict[str, Discovery] = {}

    def remember(self, file_name: str, discovery: Discovery) -> None:
        self.remembered[file_name] = discovery

    def recall(self, text: str, limit: int) -> list[RememberedDiscovery]:
        return []


class OfflineMemory:
    def remember(self, file_name: str, discovery: Discovery) -> None:
        raise DiscoveryMemoryError("database offline")

    def recall(self, text: str, limit: int) -> list[RememberedDiscovery]:
        return []


@pytest.fixture
def memory() -> RecordingMemory:
    return RecordingMemory()


def test_remembers_each_reflection_under_the_reflections_folder(memory: RecordingMemory) -> None:
    RememberingReflectionJournal(FixedNameJournal(), memory).save([GROUP_REFLECTION], "abelhas.md")

    assert list(memory.remembered) == ["reflexoes/2026-12-04-viver-em-grupo.md"]


def test_remembers_it_marked_as_a_reflection(memory: RecordingMemory) -> None:
    RememberingReflectionJournal(FixedNameJournal(), memory).save([GROUP_REFLECTION], "abelhas.md")

    assert is_reflection(memory.remembered["reflexoes/2026-12-04-viver-em-grupo.md"])


def test_a_memory_failure_still_returns_the_saved_names() -> None:
    journal = RememberingReflectionJournal(FixedNameJournal(), OfflineMemory())

    assert journal.save([GROUP_REFLECTION], "abelhas.md") == ["2026-12-04-viver-em-grupo.md"]


def test_reads_the_mark_from_the_journal_it_wraps(memory: RecordingMemory) -> None:
    wrapped = FixedNameJournal()
    wrapped.mark = "lobos.md"

    assert RememberingReflectionJournal(wrapped, memory).last_considered() == "lobos.md"
