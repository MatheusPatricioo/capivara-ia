"""A problem she runs into, the things in her world, and which of them can solve it."""

from collections.abc import Iterable
from dataclasses import dataclass
from typing import Protocol

from src.domain.world_suggestion import WORLD_THING_ID_PATTERN

MAX_DESCRIPTION_LENGTH = 200
"""A problem is described in a sentence, like "Estou com frio e a noite está chegando"."""
NEED_ID_PATTERN = WORLD_THING_ID_PATTERN
"""Needs use the same kind of id as world things, like "warmth" or "shelter_from_rain"."""


class InvalidProblemError(Exception):
    """Raised when a problem or a world resource breaks a rule (blank description, bad id...)."""


def _ensure_valid_id(value: str, kind: str) -> None:
    if not NEED_ID_PATTERN.fullmatch(value):
        raise InvalidProblemError(
            f"'{value}' is not a valid {kind} id: use lowercase letters, "
            "digits and underscores, like shelter_from_rain"
        )


@dataclass(frozen=True)
class Problem:
    """Something she needs and does not have right now.

    `need` is the id the world resources are matched against; `description` is how she
    puts it in her own words, for the diary or for an improvement request.
    """

    need: str
    description: str

    def __post_init__(self) -> None:
        _ensure_valid_id(self.need, "need")
        if not self.description.strip():
            raise InvalidProblemError(f"the problem '{self.need}' needs a description")
        if len(self.description) > MAX_DESCRIPTION_LENGTH:
            raise InvalidProblemError(
                f"a problem description must fit in {MAX_DESCRIPTION_LENGTH} characters"
            )


@dataclass(frozen=True)
class WorldResource:
    """A thing in her world and the needs it meets, like the pond meeting "thirst".

    A resource can exist and still be unavailable for now (an empty food bowl): then it
    does not solve anything until it is available again.
    """

    thing_id: str
    meets: frozenset[str]
    is_available: bool = True

    def __post_init__(self) -> None:
        _ensure_valid_id(self.thing_id, "world thing")
        if not self.meets:
            raise InvalidProblemError(f"the resource '{self.thing_id}' must meet some need")
        for need in self.meets:
            _ensure_valid_id(need, "need")

    def solves(self, problem: Problem) -> bool:
        return self.is_available and problem.need in self.meets


def find_resource_for(problem: Problem, resources: Iterable[WorldResource]) -> WorldResource | None:
    """The first available resource that meets the problem's need, or None when the world
    has nothing for it yet (that is when she writes it down and asks for an improvement).
    """
    return next((resource for resource in resources if resource.solves(problem)), None)


class WorldInventory(Protocol):
    def resources(self) -> list[WorldResource]:
        """Every thing in her world right now, with the needs it meets."""
        ...


class ResourceUser(Protocol):
    def use(self, resource: WorldResource) -> None:
        """Her body goes to the resource and uses it. The brain decides, the body shows it."""
        ...
