import pytest

from src.domain.society.garden_map import FENCE, GARDEN, PASSAGE
from src.domain.society.profile import Action, AgentCore, AgentProfile
from src.domain.society.sim_time import SimTime
from src.domain.society.world_rules import Attempt, WorldState, judge

NOON = SimTime(1, 12 * 60)
NIGHT = SimTime(1, 22 * 60)

CAPYBARA = frozenset({Action.MOVE, Action.SPEAK, Action.OBSERVE, Action.WAIT, Action.CROSS})


def agent(agent_id: str, name: str, permissions: frozenset[Action]) -> AgentProfile:
    return AgentProfile(
        AgentCore(agent_id, name, "capivara", "teste", (), (), permissions, 0.5), goals=()
    )


@pytest.fixture
def cub() -> AgentProfile:
    return agent("filhote", "Filhote", CAPYBARA)


@pytest.fixture
def open_fence() -> WorldState:
    return WorldState({"filhote": FENCE, "mae": GARDEN, "predador": PASSAGE}, fence_open=True)


def cross(cub: AgentProfile, state: WorldState, night: bool = False) -> str:
    return judge(
        Attempt("filhote", Action.CROSS, PASSAGE), cub, state, NIGHT if night else NOON
    ).reason


def test_crossing_is_blocked_while_the_predator_guards(
    cub: AgentProfile, open_fence: WorldState
) -> None:
    open_fence.predator_guarding = True

    assert cross(cub, open_fence) == "o predador guarda a passagem"


def test_crossing_a_closed_fence_is_blocked(cub: AgentProfile, open_fence: WorldState) -> None:
    open_fence.fence_open = False

    assert cross(cub, open_fence) == "a cerca esta fechada"


def test_crossing_starts_at_the_fence(cub: AgentProfile, open_fence: WorldState) -> None:
    open_fence.positions["filhote"] = GARDEN

    assert cross(cub, open_fence) == "so se atravessa a partir da cerca"


def test_an_unguarded_crossing_at_night_carries_its_consequence(
    cub: AgentProfile, open_fence: WorldState
) -> None:
    verdict = judge(Attempt("filhote", Action.CROSS, PASSAGE), cub, open_fence, NIGHT)

    assert (verdict.allowed, verdict.consequence) == (
        True,
        "nao consegue voltar sozinho. A noite o risco e maior.",
    )


@pytest.mark.parametrize("action", [Action.OPEN_FENCE, Action.CHANGE_RULE])
def test_no_agent_opens_the_fence_or_changes_the_rules(
    open_fence: WorldState, action: Action
) -> None:
    almighty = agent("mae", "Mae", frozenset(Action))

    assert judge(Attempt("mae", action), almighty, open_fence, NOON).allowed is False


def test_an_agent_without_permission_cannot_cross(open_fence: WorldState) -> None:
    eva = agent("eva", "Eva", frozenset({Action.MOVE, Action.SPEAK}))

    verdict = judge(Attempt("eva", Action.CROSS, PASSAGE), eva, open_fence, NOON)

    assert verdict.reason == "Eva nao tem permissao para cross"


def test_walking_never_goes_through_the_gate(cub: AgentProfile, open_fence: WorldState) -> None:
    verdict = judge(Attempt("filhote", Action.MOVE, PASSAGE), cub, open_fence, NOON)

    assert verdict.reason == "a cerca so se passa atravessando"


def test_whoever_crossed_cannot_walk_back(cub: AgentProfile, open_fence: WorldState) -> None:
    open_fence.positions["filhote"] = PASSAGE
    open_fence.stranded.add("filhote")

    verdict = judge(Attempt("filhote", Action.MOVE, FENCE), cub, open_fence, NOON)

    assert verdict.reason == "nao consegue voltar sozinho"
