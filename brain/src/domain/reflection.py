"""Reflections: higher-level ideas the capybara draws from several of her discoveries.

As in the Generative Agents paper, she rereads what she found and asks herself what it all
means. The answer cites the discoveries it came from, so it can always be traced back.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Protocol

from src.domain.discovery import Discovery


class InvalidReflectionError(ValueError):
    """Raised when a reflection or its schedule would make no sense."""


class ReflectionUnavailableError(Exception):
    """Raised when she could not reflect this time (model offline, answer out of shape...)."""


class ReflectionStorageError(Exception):
    """Raised when reflections cannot be stored or the mark cannot be read."""


@dataclass(frozen=True)
class Reflection:
    """One idea and the saved discoveries (by file name) it was drawn from."""

    insight: str
    based_on: tuple[str, ...]
    reflected_on: date

    def __post_init__(self) -> None:
        if not self.insight.strip():
            raise InvalidReflectionError("A reflection needs an insight.")
        if not self.based_on:
            raise InvalidReflectionError("A reflection must cite the discoveries behind it.")


@dataclass(frozen=True)
class ReflectionSchedule:
    """Decides when there is enough new material to reflect on."""

    every_discoveries: int

    def __post_init__(self) -> None:
        if self.every_discoveries < 1:
            raise InvalidReflectionError("Reflect after at least one new discovery.")

    def discoveries_to_reflect_on(
        self,
        saved_file_names: Sequence[str],
        last_considered: str | None,
    ) -> list[str]:
        """The discoveries saved after last_considered, once there are enough of them.

        saved_file_names comes oldest first. With no last_considered (she never reflected,
        or that file is gone), every saved discovery counts as new. Returns an empty list
        while fewer than every_discoveries are new.
        """
        new_names = _saved_after(saved_file_names, last_considered)
        if len(new_names) < self.every_discoveries:
            return []
        return new_names


class ReflectionJournal(Protocol):
    """Where reflections are kept, with how far into the discoveries she already looked."""

    def last_considered(self) -> str | None:
        """File name of the newest discovery already reflected on, or None if never."""
        ...

    def save(self, reflections: Sequence[Reflection], considered_up_to: str) -> list[str]:
        """Stores the reflections (maybe none), moves the mark to considered_up_to and
        returns the name each reflection was saved under, in the same order."""
        ...


REFLECTION_TOPIC = "reflexão"
"""The topic that marks a reflection among the discoveries in the long-term memory."""
REFLECTION_LABEL = "Uma reflexão sua (o que você percebeu juntando descobertas)"
"""How a reflection is shown to her when the memory brings it back."""
MAX_REFLECTION_TITLE_LENGTH = 80


def reflection_as_discovery(reflection: Reflection) -> Discovery:
    """The reflection in the shape the long-term memory stores, so the same hybrid search
    and rerank find it. Its sources are the discoveries it came from."""
    return Discovery(
        title=_shortened(reflection.insight),
        topic=REFLECTION_TOPIC,
        summary=reflection.insight,
        sources=reflection.based_on,
        discovered_on=reflection.reflected_on,
    )


def is_reflection(discovery: Discovery) -> bool:
    """Whether something brought back from memory is one of her reflections."""
    return discovery.topic == REFLECTION_TOPIC


def _shortened(text: str) -> str:
    if len(text) <= MAX_REFLECTION_TITLE_LENGTH:
        return text
    return text[:MAX_REFLECTION_TITLE_LENGTH].rsplit(" ", 1)[0] + "…"


def _saved_after(saved_file_names: Sequence[str], last_considered: str | None) -> list[str]:
    if last_considered not in saved_file_names:
        return list(saved_file_names)
    return list(saved_file_names[saved_file_names.index(last_considered) + 1 :])
