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


def test_a_rumour_is_never_held_surer_than_the_teller_held_it(cub: AgentProfile) -> None:
    unsure = Utterance("eva", "Acho que tem algo la fora.", "tem algo la fora", confidence=0.2)

    heard = hear(cub, unsure, "cerca", MORNING, ("ep1", "b1"))

    assert heard.belief and heard.belief.confidence == 0.2


def test_what_is_passed_on_as_a_doubt_is_held_as_a_hypothesis(cub: AgentProfile) -> None:
    doubt = Utterance("eva", "Acho que vi uma sombra.", "tem uma sombra", as_doubt=True)

    heard = hear(cub, doubt, "cerca", MORNING, ("ep1", "b1"))

    assert heard.belief and heard.belief.is_hypothesis


def test_a_retold_rumour_keeps_its_confidence_and_its_doubt(cub: AgentProfile) -> None:
    doubt = Utterance("jurema", "Acho que vi uma sombra.", "tem uma sombra", "", 0.3, True)

    told = retell("antonio", doubt, ()).told

    assert (told.origin, told.confidence, told.as_doubt) == ("jurema", 0.3, True)


def test_what_the_teller_leaves_out_is_named_and_never_passed_on() -> None:
    warning = Utterance("mae", "Tem um predador na passagem, e a cerca esta aberta.")

    retelling = retell("mae", warning, ("e a cerca esta aberta",))

    assert (retelling.told.words, retelling.omitted) == (
        "Tem um predador na passagem",
        ("e a cerca esta aberta",),
    )
