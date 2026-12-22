"""Speech from context: what an agent says comes from its own memories, relations and goal,
keeps the origin of what it heard, and is never the same line as the last time."""

import pytest

from src.application.society.garden_scene import run_garden_scene
from src.application.society.rule_based_speech import plant, tell
from src.application.society.social_loop import SocialLoop
from src.domain.society.audit import AuditEntry, Stage
from src.domain.society.conversation import Utterance, hear
from src.domain.society.episode import Episode, EpisodicMemory, MemorySource
from src.domain.society.profile import Action, AgentCore, AgentProfile, Bounds, Goal, Relation
from src.domain.society.sim_time import SimTime
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_sheets import read_sheets

NOON = SimTime(1, 12 * 60)


def speaker(agent_id: str, relations: dict[str, Relation], doubt: bool = False) -> AgentProfile:
    core = AgentCore(
        agent_id,
        agent_id.capitalize(),
        "teste",
        "teste",
        (),
        (),
        frozenset(Action),
        0.8,
        bounds=Bounds(retells_as_doubt=doubt),
    )
    goals = (Goal("convencer as capivaras de que as respostas estao la fora", "segredo"),)
    return AgentProfile(core, goals=goals, relations=relations)


def seen(owner: str, number: int, summary: str, importance: float) -> Episode:
    return Episode(
        f"ep{number}",
        owner,
        summary,
        (owner,),
        "cerca",
        NOON,
        importance,
        "calma",
        MemorySource.OWN_PERCEPTION,
        1.0,
    )


@pytest.fixture(scope="module")
def played() -> tuple[SocialLoop, list[AuditEntry]]:
    trail = InMemoryAuditTrail()
    return run_garden_scene(7, trail, read_sheets()), trail.entries


def eva_lines(entries: list[AuditEntry]) -> list[str]:
    return [e.text for e in entries if e.stage is Stage.SPEECH and e.agent == "eva"]


def test_eva_speaks_of_something_she_herself_saw(
    played: tuple[SocialLoop, list[AuditEntry]],
) -> None:
    loop, entries = played
    her_memories = " ".join(e.summary for e in loop.society.memories["eva"].all())

    hints = [line.split(", ")[-2] for line in eva_lines(entries)]

    assert all(hint in her_memories for hint in hints)


def test_what_eva_leaves_out_about_the_predator_shows_in_the_audit_log(
    played: tuple[SocialLoop, list[AuditEntry]],
) -> None:
    omissions = [e.text for e in played[1] if e.stage is Stage.OMISSION and e.agent == "eva"]

    assert any("predador" in omission for omission in omissions)
    assert not any("predador" in line for line in eva_lines(played[1]))


def test_eva_states_her_idea_to_whoever_she_sways_and_asks_whoever_she_does_not() -> None:
    eva = speaker("eva", {"filhote": Relation(influences=0.7), "mae": Relation(influences=0.3)})
    memory = EpisodicMemory("eva", episodes=[seen("eva", 1, "vi: a cerca se abriu", 0.8)])

    to_cub = plant(eva, {"filhote": "Filhotinha"}, memory)
    to_mother = plant(eva, {"mae": "Mae"}, memory)

    assert (to_cub and to_cub.words, to_mother and to_mother.words) == (
        "Filhotinha, a cerca se abriu, e as respostas estao la fora.",
        "Mae, a cerca se abriu, e voce nunca se perguntou o que tem depois da cerca?",
    )


def test_passing_on_what_it_heard_keeps_the_first_origin_and_confidence() -> None:
    duck = speaker("antonio", {"jurema": Relation(trusts=0.7)})
    rumour = Utterance("jurema", "Vi uma sombra.", "tem uma sombra", "eva", 0.3)
    heard = hear(duck, rumour, "jardim", NOON, ("ep1", "b1"))
    assert heard.belief is not None
    duck.hold(heard.belief, NOON)

    told = tell(duck, "filhote", "Filhotinha", EpisodicMemory("antonio", episodes=[heard.episode]))

    assert told is not None
    assert (told.first_origin, told.confidence, told.claim) == ("eva", 0.3, "tem uma sombra")


def test_whoever_retells_as_a_doubt_says_it_as_one() -> None:
    hen = speaker("jurema", {}, doubt=True)
    memory = EpisodicMemory("jurema", episodes=[seen("jurema", 1, "vi: uma sombra grande", 0.7)])

    told = tell(hen, "antonio", "Antonio", memory)

    assert told is not None and (told.as_doubt, told.confidence) == (True, 0.5)


def test_nothing_is_told_twice_to_the_same_one() -> None:
    duck = speaker("antonio", {})
    said = seen("antonio", 2, 'eu disse: "Filhotinha, eu vi: a cerca se abriu."', 0.4)
    memory = EpisodicMemory(
        "antonio", episodes=[seen("antonio", 1, "vi: a cerca se abriu", 0.8), said]
    )

    assert tell(duck, "filhote", "Filhotinha", memory) is None
