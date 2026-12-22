import pytest

from src.domain.society.episode import (
    Episode,
    EpisodicMemory,
    ForeignMemoryError,
    MemorySource,
    RecallWeights,
)
from src.domain.society.profile import (
    SELF,
    Action,
    AgentCore,
    AgentProfile,
    Belief,
    EmotionalState,
    Goal,
)
from src.domain.society.sim_time import PartOfDay, SimTime

MORNING = SimTime(1, 8 * 60)


@pytest.fixture
def mother() -> AgentProfile:
    core = AgentCore(
        agent_id="mae",
        name="Mae",
        species="capivara",
        role="protetora",
        traits=("protetora", "curiosa"),
        limits=("nao atravessa com a filha",),
        permissions=frozenset({Action.MOVE, Action.SPEAK}),
        credulity=0.4,
    )
    return AgentProfile(core, goals=(Goal("proteger a filha", "ela e pequena"),))


def belief(belief_id: str, origin: str, confidence: float) -> Belief:
    return Belief(belief_id, "as respostas estao la fora", origin, confidence, MORNING)


def episode(episode_id: str, owner: str, summary: str, at: SimTime, importance: float) -> Episode:
    return Episode(episode_id, owner, summary, (owner,), "jardim", at, importance, "calma",
                   MemorySource.OWN_PERCEPTION, 1.0)  # fmt: skip


def test_a_new_belief_supersedes_the_old_one_without_erasing_it(mother: AgentProfile) -> None:
    mother.hold(belief("b1", "eva", 0.3), MORNING)
    mother.hold(belief("b2", SELF, 0.7), MORNING.later(60))

    assert [(b.belief_id, b.superseded_by) for b in mother.beliefs] == [("b1", "b2"), ("b2", None)]


def test_only_the_newest_belief_is_current(mother: AgentProfile) -> None:
    mother.hold(belief("b1", "eva", 0.3), MORNING)
    mother.hold(belief("b2", SELF, 0.7), MORNING.later(60))

    assert [b.belief_id for b in mother.current_beliefs()] == ["b2"]


def test_every_belief_change_is_logged_with_its_reason(mother: AgentProfile) -> None:
    mother.hold(belief("b1", "eva", 0.3), MORNING)
    mother.hold(belief("b2", SELF, 0.7), MORNING.later(60))

    assert [change.reason for change in mother.changes] == ["crenca nova", "substitui a anterior"]


def test_a_feeling_change_is_logged(mother: AgentProfile) -> None:
    mother.feel(EmotionalState(fear=0.8), MORNING, "predador na passagem")

    assert mother.changes[-1].reason == "predador na passagem"


def test_permissions_come_only_from_the_core(mother: AgentProfile) -> None:
    assert not mother.may(Action.CROSS)


def test_memory_refuses_an_episode_of_another_agent() -> None:
    memory = EpisodicMemory("eva")

    with pytest.raises(ForeignMemoryError):
        memory.remember(episode("e1", "mae", "a filha dorme", MORNING, 0.2))


def test_recall_prefers_the_relevant_memory() -> None:
    memory = EpisodicMemory("mae")
    memory.remember(episode("e1", "mae", "comi capim no lago", MORNING, 0.2))
    memory.remember(episode("e2", "mae", "um predador rondou a passagem", MORNING, 0.2))

    assert memory.recall("predador na passagem", MORNING)[0].episode.episode_id == "e2"


def test_recall_prefers_the_recent_memory_when_both_fit() -> None:
    memory = EpisodicMemory("mae")
    memory.remember(episode("old", "mae", "predador na passagem", MORNING, 0.5))
    memory.remember(episode("new", "mae", "predador na passagem", MORNING.later(600), 0.5))

    assert memory.recall("predador", MORNING.later(600))[0].episode.episode_id == "new"


def test_recall_prefers_the_important_memory_when_both_fit() -> None:
    memory = EpisodicMemory("mae")
    memory.remember(episode("small", "mae", "vi a cerca", MORNING, 0.1))
    memory.remember(episode("big", "mae", "vi a cerca", MORNING, 0.9))

    assert memory.recall("cerca", MORNING)[0].episode.episode_id == "big"


def test_recall_shows_each_signal_and_their_weighted_sum() -> None:
    weights = RecallWeights(relevance=2.0, recency=0.5, importance=3.0)
    memory = EpisodicMemory("mae", weights)
    memory.remember(episode("e1", "mae", "predador na cerca", MORNING, 0.4))

    recalled = memory.recall("predador na passagem", MORNING.later(360))[0]

    assert (recalled.relevance, recalled.recency, recalled.importance, recalled.score) == (
        pytest.approx(2 / 3),
        pytest.approx(0.5),
        0.4,
        pytest.approx(2 * 2 / 3 + 0.5 * 0.5 + 3 * 0.4),
    )


@pytest.mark.parametrize(
    ("weights", "first"),
    [
        (RecallWeights(relevance=1.0, recency=0.0, importance=0.0), "relevant"),
        (RecallWeights(relevance=0.0, recency=1.0, importance=0.0), "recent"),
        (RecallWeights(relevance=0.0, recency=0.0, importance=1.0), "important"),
    ],
)
def test_the_weights_decide_which_signal_wins(weights: RecallWeights, first: str) -> None:
    memory = EpisodicMemory("mae", weights)
    memory.remember(episode("relevant", "mae", "predador na passagem", MORNING, 0.1))
    memory.remember(episode("important", "mae", "a filha nasceu", MORNING, 0.9))
    memory.remember(episode("recent", "mae", "comi capim", MORNING.later(600), 0.1))

    assert memory.recall("predador na passagem", MORNING.later(600))[0].episode.episode_id == first


def test_part_of_day_follows_the_simulated_clock() -> None:
    assert [SimTime(1, m).part_of_day for m in (7 * 60, 13 * 60, 20 * 60)] == [
        PartOfDay.MORNING,
        PartOfDay.AFTERNOON,
        PartOfDay.NIGHT,
    ]


def test_time_rolls_over_to_the_next_day() -> None:
    assert SimTime(1, 23 * 60).later(120) == SimTime(2, 60)
