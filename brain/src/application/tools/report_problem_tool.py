import logging
from typing import Protocol

from pydantic import Field

from src.application.solve_problem import ProblemOutcome
from src.application.tools.tool_arguments import (
    NonEmptyText,
    ToolArguments,
    parse_arguments,
    tool_parameters,
)
from src.domain.language_model import ToolDefinition
from src.domain.problem_solving import InvalidProblemError, Problem, WorldInventory
from src.domain.tool import ToolError
from src.domain.world_suggestion import InvalidSuggestionError, SuggestionStorageError

logger = logging.getLogger(__name__)

OUTCOME_REPLIES = {
    ProblemOutcome.USED_RESOURCE: (
        "Your world has something for this need: you are going to use it now."
    ),
    ProblemOutcome.ASKED_FOR_IMPROVEMENT: (
        "Nothing in your world meets this need yet. You wrote it in your diary and asked your "
        "creator for it. It is not in your world yet: he may build it someday."
    ),
    ProblemOutcome.ALREADY_ASKED: (
        "Nothing in your world meets this need yet, and you already asked for something like "
        "it: you wrote in your diary that you are still waiting."
    ),
}


class ProblemSolver(Protocol):
    def solve(self, problem: Problem, wish: str) -> ProblemOutcome: ...


class ReportProblemArguments(ToolArguments):
    need: NonEmptyText = Field(
        description=(
            "The need behind the problem, as a short id in English, like 'warmth' or 'thirst'. "
            "Use one of the needs your world can meet when it fits."
        )
    )
    description: NonEmptyText = Field(
        description=(
            "The problem in your own words, one sentence in Brazilian Portuguese, "
            "e.g. 'Estou com frio e a noite está chegando'."
        )
    )
    wish: NonEmptyText = Field(
        description=(
            "What would solve it if your world had nothing for it, short like a title, in "
            "Brazilian Portuguese, e.g. 'Uma fogueira perto da casinha'."
        )
    )


class ReportProblemTool:
    """Lets the capybara tell about a problem she has, so she tries to solve it.

    Her world solves it when a thing in it meets the need; otherwise she writes it in her
    diary and asks her creator for an improvement. At most one problem per conversation
    (one cycle of the live mode): a fresh tool is built for every conversation.
    """

    def __init__(self, solver: ProblemSolver, inventory: WorldInventory) -> None:
        self._solver = solver
        self._inventory = inventory
        self._has_reported = False

    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name="report_problem",
            description=(
                "When something bothers you or you need something (cold, thirst, rain...), "
                "tell it here and you try to solve it with what your world has. "
                f"{self._known_needs_sentence()} At most one problem per cycle."
            ),
            parameters=tool_parameters(ReportProblemArguments),
        )

    def run(self, arguments: dict[str, object]) -> str:
        if self._has_reported:
            raise ToolError("you already told about a problem in this cycle: one is enough")
        parsed = parse_arguments(ReportProblemArguments, arguments)
        try:
            problem = Problem(need=_need_id(parsed.need), description=parsed.description)
            outcome = self._solver.solve(problem, parsed.wish)
        except (InvalidProblemError, InvalidSuggestionError) as error:
            raise ToolError(f"invalid problem: {error}") from error
        except SuggestionStorageError as error:
            raise ToolError(f"could not save the request: {error}") from error
        self._has_reported = True
        logger.info("Problem '%s' reported: %s", problem.need, outcome)
        return OUTCOME_REPLIES[outcome]

    def _known_needs_sentence(self) -> str:
        resources = self._inventory.resources()
        needs = sorted({need for resource in resources for need in resource.meets})
        if not needs:
            return "Your world has not told you yet what it can meet."
        return f"Needs your world can meet now: {', '.join(needs)}."


def _need_id(need: str) -> str:
    """'Cooling Off' and 'cooling-off' become 'cooling_off': small models vary the format."""
    return need.strip().lower().replace(" ", "_").replace("-", "_")
