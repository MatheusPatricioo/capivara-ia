from datetime import date
from pathlib import Path

import pytest

from src.domain.reflection import Reflection
from src.infrastructure.markdown_discovery_repository import MarkdownDiscoveryRepository
from src.infrastructure.markdown_reflection_journal import (
    MARK_FILE_NAME,
    REFLECTIONS_FOLDER_NAME,
    MarkdownReflectionJournal,
)

GROUP_REFLECTION = Reflection(
    insight="Viver em grupo protege os animais.",
    based_on=("2026-12-01-lobos.md", "2026-12-02-abelhas.md"),
    reflected_on=date(2026, 12, 4),
)


@pytest.fixture
def journal(tmp_path: Path) -> MarkdownReflectionJournal:
    return MarkdownReflectionJournal(tmp_path)


def saved_text(discoveries_dir: Path, file_name: str) -> str:
    return (discoveries_dir / REFLECTIONS_FOLDER_NAME / file_name).read_text(encoding="utf-8")


def test_there_is_no_mark_before_the_first_reflection(journal: MarkdownReflectionJournal) -> None:
    assert journal.last_considered() is None


def test_names_the_file_after_the_date_and_the_insight(
    journal: MarkdownReflectionJournal,
) -> None:
    file_names = journal.save([GROUP_REFLECTION], considered_up_to="2026-12-02-abelhas.md")

    assert file_names == ["2026-12-04-viver-em-grupo-protege-os-animais.md"]


def test_writes_the_insight_and_where_it_came_from(
    journal: MarkdownReflectionJournal, tmp_path: Path
) -> None:
    [file_name] = journal.save([GROUP_REFLECTION], considered_up_to="2026-12-02-abelhas.md")

    text = saved_text(tmp_path, file_name)

    assert "Viver em grupo protege os animais." in text
    assert "- 2026-12-01-lobos.md\n- 2026-12-02-abelhas.md" in text


def test_reads_back_the_mark_it_saved(journal: MarkdownReflectionJournal) -> None:
    journal.save([GROUP_REFLECTION], considered_up_to="2026-12-02-abelhas.md")

    assert journal.last_considered() == "2026-12-02-abelhas.md"


def test_moves_the_mark_even_with_no_reflection(journal: MarkdownReflectionJournal) -> None:
    journal.save([], considered_up_to="2026-12-02-abelhas.md")

    assert journal.last_considered() == "2026-12-02-abelhas.md"


def test_never_overwrites_a_reflection_with_the_same_name(
    journal: MarkdownReflectionJournal,
) -> None:
    first = journal.save([GROUP_REFLECTION], considered_up_to="a.md")
    second = journal.save([GROUP_REFLECTION], considered_up_to="b.md")

    assert first != second


def test_an_empty_mark_file_means_no_mark(
    journal: MarkdownReflectionJournal, tmp_path: Path
) -> None:
    (tmp_path / REFLECTIONS_FOLDER_NAME).mkdir()
    (tmp_path / REFLECTIONS_FOLDER_NAME / MARK_FILE_NAME).write_text("\n", encoding="utf-8")

    assert journal.last_considered() is None


def test_reflections_are_not_listed_among_the_discoveries(
    journal: MarkdownReflectionJournal, tmp_path: Path
) -> None:
    journal.save([GROUP_REFLECTION], considered_up_to="2026-12-02-abelhas.md")

    assert MarkdownDiscoveryRepository(tmp_path).saved_file_names() == []
