from collections.abc import Callable
from datetime import date

import pytest

from src.application.repeated_suggestions import EarlierSuggestion
from src.application.solve_problem import EarlierSuggestions, ProblemOutcome, SolveProblem
from src.domain.problem_solving import Problem, WorldResource
from src.domain.text_embedding import EmbeddingError
from src.domain.world_suggestion import (
    InvalidSuggestionError,
    SuggestionOrigin,
    SuggestionStorageError,
    WorldSuggestion,
    WorldSuggestionRepository,
)
from tests.fakes.in_memory_suggestions import InMemorySuggestionArchive

TODAY = date(2026, 12, 7)
COLD = Problem(need="warmth", description="Estou com frio e a noite está chegando")
WISH = "Uma fogueira perto da casinha"
FLOWER_FIRE = WorldResource(thing_id="flower_fire", meets=frozenset({"warmth"}))
POND = WorldResource(thing_id="pond", meets=frozenset({"thirst"}))
EARLIER_FIRE_REQUEST = EarlierSuggestion(request="Uma fogueira no jardim", similarity=0.91)


class FixedInventory:
    def __init__(self, resources: list[WorldResource]) -> None:
        self._resources = resources

    def resources(self) -> list[WorldResource]:
        return self._resources


class RecordingResourceUser:
    def __init__(self) -> None:
        self.used: list[WorldResource] = []

    def use(self, resource: WorldResource) -> None:
        self.used.append(resource)


class RecordedThoughts:
    def __init__(self) -> None:
        self.thoughts: list[str] = []

    def keep(self, thought: str) -> None:
        self.thoughts.append(thought)


class FixedEarlierSuggestions:
    def __init__(self, earlier: EarlierSuggestion | None) -> None:
        self._earlier = earlier

    def earlier_version_of(self, request: str) -> EarlierSuggestion | None:
        return self._earlier


class OfflineEarlierSuggestions:
    def earlier_version_of(self, request: str) -> EarlierSuggestion | None:
        raise EmbeddingError("embedding model offline")


class FailingSuggestionRepository:
    def save(self, suggestion: WorldSuggestion) -> str:
        raise SuggestionStorageError("disk full")


@pytest.fixture
def resource_user() -> RecordingResourceUser:
    return RecordingResourceUser()


@pytest.fixture
def diary() -> RecordedThoughts:
    return RecordedThoughts()


@pytest.fixture
def suggestions() -> InMemorySuggestionArchive:
    return InMemorySuggestionArchive()


SolverFactory = Callable[..., SolveProblem]
"""Builds the solver with the fakes above; tests pass only what they change."""


@pytest.fixture
def make_solver(
    resource_user: RecordingResourceUser,
    diary: RecordedThoughts,
    suggestions: InMemorySuggestionArchive,
) -> SolverFactory:
    def build(
        resources: list[WorldResource],
        earlier: EarlierSuggestion | None = None,
        earlier_suggestions: EarlierSuggestions | None = None,
        suggestion_repository: WorldSuggestionRepository | None = None,
    ) -> SolveProblem:
        return SolveProblem(
            inventory=FixedInventory(resources),
            resource_user=resource_user,
            thought_keeper=diary,
            suggestions=suggestion_repository or suggestions,
            earlier_suggestions=earlier_suggestions or FixedEarlierSuggestions(earlier),
            today=lambda: TODAY,
        )

    return build


# A resource in the world solves it ------------------------------------------------------


def test_uses_the_resource_that_meets_the_need(
    make_solver: SolverFactory, resource_user: RecordingResourceUser
) -> None:
    make_solver([POND, FLOWER_FIRE]).solve(COLD, WISH)

    assert resource_user.used == [FLOWER_FIRE]


def test_reports_that_she_used_a_resource(make_solver: SolverFactory) -> None:
    assert make_solver([FLOWER_FIRE]).solve(COLD, WISH) is ProblemOutcome.USED_RESOURCE


def test_writes_nothing_when_a_resource_solves_it(
    make_solver: SolverFactory, diary: RecordedThoughts, suggestions: InMemorySuggestionArchive
) -> None:
    make_solver([FLOWER_FIRE]).solve(COLD, WISH)

    assert diary.thoughts == []
    assert suggestions.suggestions == []


# Nothing in the world solves it ---------------------------------------------------------


def test_asks_for_an_improvement_when_nothing_meets_the_need(make_solver: SolverFactory) -> None:
    assert make_solver([POND]).solve(COLD, WISH) is ProblemOutcome.ASKED_FOR_IMPROVEMENT


def test_saves_the_wish_as_a_suggestion_born_from_the_problem(
    make_solver: SolverFactory, suggestions: InMemorySuggestionArchive
) -> None:
    make_solver([POND]).solve(COLD, WISH)

    assert suggestions.suggestions == [
        WorldSuggestion(
            request=WISH,
            reason="Estou com frio e a noite está chegando. Procurei pelo meu mundo e não "
            "achei nada que ajudasse.",
            inspired_by="Estou com frio e a noite está chegando",
            suggested_on=TODAY,
            origin=SuggestionOrigin.PROBLEM,
        )
    ]


def test_writes_in_the_diary_what_she_asked_for(
    make_solver: SolverFactory, diary: RecordedThoughts
) -> None:
    make_solver([POND]).solve(COLD, WISH)

    assert diary.thoughts == [
        "Estou com frio e a noite está chegando. Procurei pelo meu mundo e não achei nada "
        "que ajudasse. Pedi ao meu criador: Uma fogueira perto da casinha."
    ]


def test_does_not_go_anywhere_when_nothing_meets_the_need(
    make_solver: SolverFactory, resource_user: RecordingResourceUser
) -> None:
    make_solver([POND]).solve(COLD, WISH)

    assert resource_user.used == []


def test_asks_when_the_only_resource_for_the_need_is_unavailable(
    make_solver: SolverFactory,
) -> None:
    put_out_fire = WorldResource(
        thing_id="flower_fire", meets=frozenset({"warmth"}), is_available=False
    )

    assert make_solver([put_out_fire]).solve(COLD, WISH) is ProblemOutcome.ASKED_FOR_IMPROVEMENT


# She already asked for it ---------------------------------------------------------------


def test_reports_that_she_already_asked(make_solver: SolverFactory) -> None:
    outcome = make_solver([POND], earlier=EARLIER_FIRE_REQUEST).solve(COLD, WISH)

    assert outcome is ProblemOutcome.ALREADY_ASKED


def test_does_not_ask_twice_for_the_same_wish(
    make_solver: SolverFactory, suggestions: InMemorySuggestionArchive
) -> None:
    make_solver([POND], earlier=EARLIER_FIRE_REQUEST).solve(COLD, WISH)

    assert suggestions.suggestions == []


def test_writes_in_the_diary_that_she_is_still_waiting(
    make_solver: SolverFactory, diary: RecordedThoughts
) -> None:
    make_solver([POND], earlier=EARLIER_FIRE_REQUEST).solve(COLD, WISH)

    assert diary.thoughts == [
        "Estou com frio e a noite está chegando. Ainda não tem nada no meu mundo que ajude. "
        "Já pedi isso ao meu criador antes: Uma fogueira no jardim."
    ]


def test_asks_anyway_when_repeats_cannot_be_checked(make_solver: SolverFactory) -> None:
    solver = make_solver([POND], earlier_suggestions=OfflineEarlierSuggestions())

    assert solver.solve(COLD, WISH) is ProblemOutcome.ASKED_FOR_IMPROVEMENT


# Failures -------------------------------------------------------------------------------


def test_rejects_a_blank_wish_before_writing_anything(
    make_solver: SolverFactory, diary: RecordedThoughts
) -> None:
    with pytest.raises(InvalidSuggestionError):
        make_solver([POND]).solve(COLD, "   ")

    assert diary.thoughts == []


def test_raises_when_the_request_cannot_be_saved(make_solver: SolverFactory) -> None:
    solver = make_solver([POND], suggestion_repository=FailingSuggestionRepository())

    with pytest.raises(SuggestionStorageError):
        solver.solve(COLD, WISH)


def test_does_not_write_that_she_asked_when_the_request_was_not_saved(
    make_solver: SolverFactory, diary: RecordedThoughts
) -> None:
    solver = make_solver([POND], suggestion_repository=FailingSuggestionRepository())

    with pytest.raises(SuggestionStorageError):
        solver.solve(COLD, WISH)

    assert diary.thoughts == []
