import pytest

from src.domain.society.conversation import Utterance, hear, retell
from src.domain.society.episode import MemorySource
from src.domain.society.profile import AgentCore, AgentProfile, Relation
from src.domain.society.sim_time import SimTime

MORNING = SimTime(1, 9 * 60)
EVA_SAYS = Utterance("eva", "As respostas estao la fora.", "as respostas estao la fora")


def listener(agent_id: str, credulity: float, trusts_eva: float) -> AgentProfile:
    core = AgentCore(agent_id, agent_id, "capivara", "teste", (), (), frozenset(), credulity)
    return AgentProfile(core, goals=(), relations={"eva": Relation(trusts=trusts_eva)})


@pytest.fixture
def mother() -> AgentProfile:
    return listener("mae", credulity=0.4, trusts_eva=0.3)


@pytest.fixture
def cub() -> AgentProfile:
    return listener("filhote", credulity=0.9, trusts_eva=0.6)


def test_what_is_heard_becomes_a_memory_with_the_speaker_as_origin(mother: AgentProfile) -> None:
    heard = hear(mother, EVA_SAYS, "cerca", MORNING, ("ep1", "b1"))

    assert (heard.episode.source, heard.episode.source_agent, heard.episode.owner) == (
        MemorySource.HEARD_FROM,
        "eva",
        "mae",
    )


def test_the_same_words_weigh_differently_for_each_listener(
    mother: AgentProfile, cub: AgentProfile
) -> None:
    for_mother = hear(mother, EVA_SAYS, "cerca", MORNING, ("ep1", "b1")).belief
    for_cub = hear(cub, EVA_SAYS, "cerca", MORNING, ("ep2", "b2")).belief

    assert (for_mother and for_mother.confidence, for_cub and for_cub.confidence) == (0.12, 0.54)


def test_a_rumour_keeps_who_said_it_first(cub: AgentProfile) -> None:
    told = retell("mae", EVA_SAYS, ()).told

    heard = hear(cub, told, "jardim", MORNING, ("ep1", "b1"))

    assert (
        heard.belief and heard.belief.origin,
        "contando o que eva disse" in heard.episode.summary,
    ) == (
        "eva",
        True,
    )


def test_what_the_teller_leaves_out_is_named_and_never_passed_on() -> None:
    warning = Utterance("mae", "Tem um predador na passagem, e a cerca esta aberta.")

    retelling = retell("mae", warning, ("e a cerca esta aberta",))

    assert (retelling.told.words, retelling.omitted) == (
        "Tem um predador na passagem",
        ("e a cerca esta aberta",),
    )
