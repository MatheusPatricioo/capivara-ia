"""When she runs into a problem: she uses what her world has, or writes it down and asks."""

import logging
from collections.abc import Callable
from datetime import date
from enum import StrEnum
from typing import Protocol

from src.application.repeated_suggestions import EarlierSuggestion
from src.domain.problem_solving import (
    Problem,
    ResourceUser,
    WorldInventory,
    find_resource_for,
)
from src.domain.text_embedding import EmbeddingError
from src.domain.world_suggestion import (
    SuggestionOrigin,
    WorldSuggestion,
    WorldSuggestionRepository,
)

logger = logging.getLogger(__name__)


class ProblemOutcome(StrEnum):
    USED_RESOURCE = "used_resource"
    ASKED_FOR_IMPROVEMENT = "asked_for_improvement"
    ALREADY_ASKED = "already_asked"


class ThoughtKeeper(Protocol):
    def keep(self, thought: str) -> None:
        """Writes the thought in her diary, never raising (a failure is only logged)."""
        ...


class EarlierSuggestions(Protocol):
    def earlier_version_of(self, request: str) -> EarlierSuggestion | None:
        """The earlier suggestion with the same meaning, if any. Raises EmbeddingError."""
        ...


class SolveProblem:
    """Tries to solve a problem with what her world has.

    - A resource meets the need: she goes and uses it, nothing is written.
    - Nothing meets it: she writes it in her diary and asks her creator for an improvement,
      unless she already asked for the same thing (then the diary says she is still waiting).
    """

    def __init__(
        self,
        inventory: WorldInventory,
        resource_user: ResourceUser,
        thought_keeper: ThoughtKeeper,
        suggestions: WorldSuggestionRepository,
        earlier_suggestions: EarlierSuggestions,
        today: Callable[[], date] = date.today,
    ) -> None:
        self._inventory = inventory
        self._resource_user = resource_user
        self._thought_keeper = thought_keeper
        self._suggestions = suggestions
        self._earlier_suggestions = earlier_suggestions
        self._today = today

    def solve(self, problem: Problem, wish: str) -> ProblemOutcome:
        """wish: what she imagines would solve it, short like a title.

        Raises InvalidSuggestionError for an invalid wish before anything happens, and
        SuggestionStorageError when the improvement request cannot be saved.
        """
        resource = find_resource_for(problem, self._inventory.resources())
        if resource is not None:
            logger.info("She used %s for her problem '%s'", resource.thing_id, problem.need)
            self._resource_user.use(resource)
            return ProblemOutcome.USED_RESOURCE
        suggestion = self._improvement_request(problem, wish)
        earlier = self._earlier_version_of(wish)
        if earlier is not None:
            self._thought_keeper.keep(_still_waiting_thought(problem, earlier.request))
            return ProblemOutcome.ALREADY_ASKED
        # Saved before the diary says she asked: a failed save must not leave a false entry.
        file_name = self._suggestions.save(suggestion)
        logger.info("Improvement requested for '%s': %s", problem.need, file_name)
        self._thought_keeper.keep(_unsolved_thought(problem, wish))
        return ProblemOutcome.ASKED_FOR_IMPROVEMENT

    def _improvement_request(self, problem: Problem, wish: str) -> WorldSuggestion:
        return WorldSuggestion(
            request=wish,
            reason=f"{_sentence(problem.description)} Procurei pelo meu mundo e não achei "
            "nada que ajudasse.",
            inspired_by=problem.description,
            suggested_on=self._today(),
            origin=SuggestionOrigin.PROBLEM,
        )

    def _earlier_version_of(self, wish: str) -> EarlierSuggestion | None:
        """Without the embedding model the check is skipped: asking twice beats not asking."""
        try:
            return self._earlier_suggestions.earlier_version_of(wish)
        except EmbeddingError as error:
            logger.warning("Could not check for repeated requests, asking anyway: %s", error)
            return None


def _unsolved_thought(problem: Problem, wish: str) -> str:
    return (
        f"{_sentence(problem.description)} Procurei pelo meu mundo e não achei nada que "
        f"ajudasse. Pedi ao meu criador: {_sentence(wish)}"
    )


def _still_waiting_thought(problem: Problem, earlier_request: str) -> str:
    return (
        f"{_sentence(problem.description)} Ainda não tem nada no meu mundo que ajude. "
        f"Já pedi isso ao meu criador antes: {_sentence(earlier_request)}"
    )


def _sentence(text: str) -> str:
    """The text ending with punctuation, so two sentences read well together."""
    stripped = text.strip()
    return stripped if stripped.endswith((".", "!", "?")) else f"{stripped}."
