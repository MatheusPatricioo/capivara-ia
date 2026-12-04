"""Reflections: higher-level ideas the capybara draws from several of her discoveries.

As in the Generative Agents paper, she rereads what she found and asks herself what it all
means. The answer cites the discoveries it came from, so it can always be traced back.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Protocol


class InvalidReflectionError(ValueError):
    """Raised when a reflection or its schedule would make no sense."""


class ReflectionUnavailableError(Exception):
    """Raised when she could not reflect this time (model offline, answer out of shape...)."""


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

    def save(self, reflections: Sequence[Reflection], considered_up_to: str) -> None:
        """Stores the reflections (maybe none) and moves the mark to considered_up_to."""
        ...


def _saved_after(saved_file_names: Sequence[str], last_considered: str | None) -> list[str]:
    if last_considered not in saved_file_names:
        return list(saved_file_names)
    return list(saved_file_names[saved_file_names.index(last_considered) + 1 :])
