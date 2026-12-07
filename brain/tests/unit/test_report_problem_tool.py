import pytest

from src.application.solve_problem import ProblemOutcome
from src.application.tools.report_problem_tool import ReportProblemTool
from src.domain.problem_solving import Problem, WorldResource
from src.domain.tool import ToolError
from src.domain.world_suggestion import InvalidSuggestionError, SuggestionStorageError

COLD = {
    "need": "warmth",
    "description": "Estou com frio e a noite está chegando",
    "wish": "Uma fogueira perto da casinha",
}
POND = WorldResource(thing_id="pond", meets=frozenset({"thirst", "cooling_off"}))
GAZEBO = WorldResource(thing_id="gazebo", meets=frozenset({"shade"}))


class FixedInventory:
    def __init__(self, resources: list[WorldResource]) -> None:
        self._resources = resources

    def resources(self) -> list[WorldResource]:
        return self._resources


class RecordingSolver:
    """Answers with a fixed outcome and keeps what it was asked to solve."""

    def __init__(self, outcome: ProblemOutcome = ProblemOutcome.ASKED_FOR_IMPROVEMENT) -> None:
        self._outcome = outcome
        self.solved: list[tuple[Problem, str]] = []

    def solve(self, problem: Problem, wish: str) -> ProblemOutcome:
        self.solved.append((problem, wish))
        return self._outcome


class FailingSolver:
    def __init__(self, error: Exception) -> None:
        self._error = error

    def solve(self, problem: Problem, wish: str) -> ProblemOutcome:
        raise self._error


@pytest.fixture
def solver() -> RecordingSolver:
    return RecordingSolver()


@pytest.fixture
def tool(solver: RecordingSolver) -> ReportProblemTool:
    return ReportProblemTool(solver, FixedInventory([POND, GAZEBO]))


def test_hands_the_problem_and_the_wish_to_the_solver(
    tool: ReportProblemTool, solver: RecordingSolver
) -> None:
    tool.run(COLD)

    assert solver.solved == [
        (
            Problem(need="warmth", description="Estou com frio e a noite está chegando"),
            "Uma fogueira perto da casinha",
        )
    ]


def test_turns_a_need_written_with_spaces_into_an_id(
    tool: ReportProblemTool, solver: RecordingSolver
) -> None:
    tool.run({**COLD, "need": " Cooling Off "})

    assert solver.solved[0][0].need == "cooling_off"


def test_tells_her_when_she_asked_for_an_improvement(tool: ReportProblemTool) -> None:
    assert "asked your creator" in tool.run(COLD)


def test_tells_her_when_her_world_solves_it() -> None:
    tool = ReportProblemTool(RecordingSolver(ProblemOutcome.USED_RESOURCE), FixedInventory([]))

    assert "use it now" in tool.run(COLD)


def test_tells_her_when_she_already_asked() -> None:
    tool = ReportProblemTool(RecordingSolver(ProblemOutcome.ALREADY_ASKED), FixedInventory([]))

    assert "still waiting" in tool.run(COLD)


def test_describes_the_needs_her_world_can_meet(tool: ReportProblemTool) -> None:
    assert "Needs your world can meet now: cooling_off, shade, thirst." in (
        tool.definition.description
    )


def test_says_when_the_world_has_not_sent_its_needs_yet(solver: RecordingSolver) -> None:
    tool = ReportProblemTool(solver, FixedInventory([]))

    assert "has not told you yet" in tool.definition.description


def test_accepts_only_one_problem_per_cycle(tool: ReportProblemTool) -> None:
    tool.run(COLD)

    with pytest.raises(ToolError, match="already told about a problem"):
        tool.run(COLD)


def test_rejects_a_need_that_cannot_be_an_id(tool: ReportProblemTool) -> None:
    with pytest.raises(ToolError, match="invalid problem"):
        tool.run({**COLD, "need": "calor!"})


def test_rejects_a_missing_wish(tool: ReportProblemTool) -> None:
    with pytest.raises(ToolError, match="wish"):
        tool.run({"need": "warmth", "description": "Estou com frio"})


def test_reports_an_invalid_wish_as_a_tool_error() -> None:
    tool = ReportProblemTool(FailingSolver(InvalidSuggestionError("too long")), FixedInventory([]))

    with pytest.raises(ToolError, match="invalid problem: too long"):
        tool.run(COLD)


def test_reports_a_request_that_could_not_be_saved() -> None:
    tool = ReportProblemTool(FailingSolver(SuggestionStorageError("disk full")), FixedInventory([]))

    with pytest.raises(ToolError, match="could not save the request"):
        tool.run(COLD)


def test_a_failed_report_does_not_use_up_the_cycle(solver: RecordingSolver) -> None:
    tool = ReportProblemTool(solver, FixedInventory([]))
    with pytest.raises(ToolError):
        tool.run({**COLD, "need": "calor!"})

    tool.run(COLD)

    assert len(solver.solved) == 1
