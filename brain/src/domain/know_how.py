from dataclasses import dataclass
from datetime import date
from typing import Protocol


@dataclass(frozen=True)
class Skill:
    """Something the capybara learned how to do, and the search that taught her."""

    name: str
    learned_from: str
    learned_on: date


class KnowHowError(Exception):
    """Raised when what she knows how to do cannot be read or written."""


class KnowHow(Protocol):
    """What she has learned how to do. Kept across days: once learned, a skill stays."""

    def knows(self, skill_name: str) -> bool: ...

    def learn(self, skill: Skill) -> None:
        """Remembers the skill; learning one she already knows keeps the first time."""
        ...
