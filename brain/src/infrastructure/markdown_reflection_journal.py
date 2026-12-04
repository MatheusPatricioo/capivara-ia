from collections.abc import Sequence
from pathlib import Path

from src.domain.reflection import Reflection, ReflectionStorageError
from src.infrastructure.safe_file_names import free_dated_file_path, is_inside

REFLECTIONS_FOLDER_NAME = "reflexoes"
MARK_FILE_NAME = "ultima-descoberta-considerada.txt"
FILE_EXTENSION = ".md"
# The Markdown layout of one reflection.
TITLE_LINE = "# Reflexão"
DATE_PREFIX = "- **Data:** "
INSIGHT_HEADING = "## O que eu percebi"
SOURCES_HEADING = "## De onde veio"
LIST_ITEM_PREFIX = "- "


class MarkdownReflectionJournal:
    """Keeps each reflection as a Markdown file in reflexoes/, inside the discoveries folder.

    The mark (the newest discovery already reflected on) is a one-line text file next to
    them. Being a subfolder, reflexoes/ is not listed among the discoveries themselves.
    """

    def __init__(self, discoveries_dir: Path) -> None:
        self._discoveries_dir = discoveries_dir.resolve()
        self._reflections_dir = self._discoveries_dir / REFLECTIONS_FOLDER_NAME

    def last_considered(self) -> str | None:
        mark_file = self._reflections_dir / MARK_FILE_NAME
        try:
            mark = mark_file.read_text(encoding="utf-8").strip()
        except FileNotFoundError:
            return None
        except (OSError, UnicodeDecodeError) as error:
            raise ReflectionStorageError(f"could not read the reflection mark: {error}") from error
        return mark or None

    def save(self, reflections: Sequence[Reflection], considered_up_to: str) -> list[str]:
        try:
            self._reflections_dir.mkdir(parents=True, exist_ok=True)
            file_names = [self._write(reflection) for reflection in reflections]
            (self._reflections_dir / MARK_FILE_NAME).write_text(
                considered_up_to + "\n", encoding="utf-8"
            )
        except OSError as error:
            raise ReflectionStorageError(f"could not save the reflections: {error}") from error
        return file_names

    def _write(self, reflection: Reflection) -> str:
        file_path = free_dated_file_path(
            self._reflections_dir, reflection.reflected_on, reflection.insight, FILE_EXTENSION
        )
        if not is_inside(self._discoveries_dir, file_path):
            raise ReflectionStorageError(
                f"refusing to write outside the discoveries folder: {file_path}"
            )
        with file_path.open("x", encoding="utf-8") as reflection_file:
            reflection_file.write(_to_markdown(reflection))
        return file_path.name


def _to_markdown(reflection: Reflection) -> str:
    source_lines = "\n".join(f"{LIST_ITEM_PREFIX}{source}" for source in reflection.based_on)
    return (
        f"{TITLE_LINE}\n\n"
        f"{DATE_PREFIX}{reflection.reflected_on.isoformat()}\n\n"
        f"{INSIGHT_HEADING}\n\n"
        f"{reflection.insight}\n\n"
        f"{SOURCES_HEADING}\n\n"
        f"{source_lines}\n"
    )
