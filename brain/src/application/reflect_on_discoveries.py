import logging
from collections.abc import Callable
from datetime import date

from pydantic import BaseModel, ValidationError

from src.domain.discovery import Discovery, DiscoveryArchive, DiscoveryStorageError
from src.domain.language_model import (
    ChatMessage,
    LanguageModelError,
    Role,
    StructuredLanguageModel,
)
from src.domain.reflection import (
    Reflection,
    ReflectionJournal,
    ReflectionSchedule,
    ReflectionUnavailableError,
)

MAX_REFLECTIONS = 3
MAX_DISCOVERIES_PER_REFLECTION = 10
"""Only the newest new discoveries go to the model, so the prompt stays small."""

REFLECTION_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "reflections": {
            "type": "array",
            "maxItems": MAX_REFLECTIONS,
            "items": {
                "type": "object",
                "properties": {
                    "insight": {"type": "string"},
                    "based_on": {"type": "array", "items": {"type": "integer"}},
                },
                "required": ["insight", "based_on"],
            },
        }
    },
    "required": ["reflections"],
}

logger = logging.getLogger(__name__)


class _ReflectionData(BaseModel):
    insight: str
    based_on: list[int]


class _ReflectionsData(BaseModel):
    reflections: list[_ReflectionData]


class ReflectOnDiscoveries:
    """She rereads her newest discoveries and writes down what they mean together.

    The model cites discoveries by their number in the prompt ([1], [2]...), which a small
    model gets right far more often than file names; the numbers are turned back into
    file names here, and a number that is not in the list is dropped.
    """

    def __init__(
        self,
        archive: DiscoveryArchive,
        journal: ReflectionJournal,
        schedule: ReflectionSchedule,
        language_model: StructuredLanguageModel,
        instructions: str,
        today: Callable[[], date] = date.today,
    ) -> None:
        self._archive = archive
        self._journal = journal
        self._schedule = schedule
        self._language_model = language_model
        self._instructions = instructions
        self._today = today

    def reflect(self) -> list[Reflection]:
        """The reflections written now: none while it is not yet time.

        Raises ReflectionUnavailableError when the model fails; the mark then stays put,
        so the same discoveries are tried again next time.
        """
        new_names = self._schedule.discoveries_to_reflect_on(
            self._archive.saved_file_names(), self._journal.last_considered()
        )
        if not new_names:
            return []
        discoveries = self._readable(new_names[-MAX_DISCOVERIES_PER_REFLECTION:])
        reflections = self._ask_model(discoveries) if discoveries else []
        self._journal.save(reflections, considered_up_to=new_names[-1])
        logger.info("Reflected on %d discoveries: %d ideas", len(discoveries), len(reflections))
        return reflections

    def _readable(self, file_names: list[str]) -> dict[str, Discovery]:
        discoveries: dict[str, Discovery] = {}
        for file_name in file_names:
            try:
                discoveries[file_name] = self._archive.read(file_name)
            except DiscoveryStorageError as error:
                logger.warning("Leaving %s out of the reflection: %s", file_name, error)
        return discoveries

    def _ask_model(self, discoveries: dict[str, Discovery]) -> list[Reflection]:
        messages = [
            ChatMessage(role=Role.SYSTEM, content=self._instructions),
            ChatMessage(role=Role.USER, content=_numbered(list(discoveries.values()))),
        ]
        try:
            reply = self._language_model.complete_json(messages, REFLECTION_SCHEMA)
            answer = _ReflectionsData.model_validate(reply.data)
        except (LanguageModelError, ValidationError) as error:
            raise ReflectionUnavailableError(f"she could not reflect: {error}") from error
        file_names = list(discoveries)
        reflections = [self._to_reflection(item, file_names) for item in answer.reflections]
        return [reflection for reflection in reflections if reflection is not None][
            :MAX_REFLECTIONS
        ]

    def _to_reflection(self, item: _ReflectionData, file_names: list[str]) -> Reflection | None:
        based_on = tuple(
            dict.fromkeys(
                file_names[number - 1] for number in item.based_on if 1 <= number <= len(file_names)
            )
        )
        if not item.insight.strip() or not based_on:
            logger.warning("Dropping a reflection without insight or real sources: %s", item)
            return None
        return Reflection(item.insight.strip(), based_on, self._today())


def _numbered(discoveries: list[Discovery]) -> str:
    entries = [
        f"[{number}] {discovery.title} ({discovery.topic})\n{discovery.summary}"
        for number, discovery in enumerate(discoveries, start=1)
    ]
    return "DISCOVERIES:\n\n" + "\n\n".join(entries)
