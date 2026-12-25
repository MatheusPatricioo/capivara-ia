"""Interviews after the garden scene or in a saved world: answers come only from the
animal's own state, name their sources, and the same seed gives the same interviews."""

import pytest

from src.application.society.garden_scene import run_garden_scene
from src.application.society.social_loop import SocialLoop
from src.domain.society.interview import QUESTIONS, Interview, ask, interview
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_sheets import read_sheets
from src.infrastructure.society_store import InMemorySocietyStore
from src.run_society_interview import interviews, saved_world, scene, told


@pytest.fixture(scope="module")
def loop() -> SocialLoop:
    return run_garden_scene(7, InMemoryAuditTrail(), read_sheets())


def names(loop: SocialLoop) -> dict[str, str]:
    return {agent_id: p.core.name for agent_id, p in loop.society.profiles.items()}


def of(loop: SocialLoop, agent: str, extra: tuple[str, ...] = ()) -> Interview:
    society = loop.society
    return interview(
        society.profiles[agent], society.memories[agent], names(loop), loop.clock, extra
    )


def test_every_animal_answers_every_standard_question(loop: SocialLoop) -> None:
    keys = [q.key for q in QUESTIONS]
    for agent in sorted(loop.society.profiles):
        assert [a.question.key for a in of(loop, agent).answers] == keys
        assert all(a.text for a in of(loop, agent).answers)


def test_answers_rest_only_on_the_animals_own_memories_and_beliefs(loop: SocialLoop) -> None:
    for agent in sorted(loop.society.profiles):
        own = {e.episode_id for e in loop.society.memories[agent].all()}
        own |= {b.belief_id for b in loop.society.profiles[agent].beliefs}
        cited = {
            s for a in of(loop, agent, ("o que aconteceu na cerca?",)).answers for s in a.sources
        }
        assert cited <= own, agent


def test_the_mother_trusts_her_cub_and_fears_the_predator(loop: SocialLoop) -> None:
    trust = of(loop, "mae").answers[2].text
    assert trust.startswith("Confio mais em Filhotinha")
    assert "medo de Predador" in trust


def test_a_belief_heard_from_another_says_who_told_it(loop: SocialLoop) -> None:
    beliefs = of(loop, "filhote").answers[3].text
    assert "ouvi de Mãe" in beliefs


def test_a_free_question_is_answered_from_what_matches_its_words(loop: SocialLoop) -> None:
    answer = of(loop, "filhote", ("o que aconteceu na cerca?",)).answers[-1]
    assert answer.text.startswith("Lembro que")
    assert answer.sources


def test_a_question_about_nothing_it_lived_gets_an_honest_no(loop: SocialLoop) -> None:
    society = loop.society
    answer = ask(society.memories["eva"], "xyzzy plutao", names(loop), loop.clock)
    assert (answer.text, answer.sources) == ("Nao lembro de nada sobre isso.", ())


def test_the_same_seed_gives_the_same_interviews() -> None:
    first = [told(r) for r in interviews(scene(7), ["mae", "eva"], ("e a cerca?",))]
    second = [told(r) for r in interviews(scene(7), ["mae", "eva"], ("e a cerca?",))]
    assert first == second


def test_an_unknown_animal_is_refused(loop: SocialLoop) -> None:
    with pytest.raises(SystemExit, match="bicho desconhecido: dragao"):
        interviews(loop, ["dragao"], ())


def test_a_saved_world_answers_as_it_was_when_saved(loop: SocialLoop) -> None:
    store = InMemorySocietyStore()
    store.save("jardim", loop.snapshot())

    saved = saved_world(store, "jardim")

    assert saved.clock == loop.clock
    asked = ("o que aconteceu na cerca?",)
    assert [told(r) for r in interviews(saved, [], asked)] == [
        told(r) for r in interviews(loop, [], asked)
    ]


def test_a_world_that_was_never_saved_is_refused() -> None:
    with pytest.raises(SystemExit, match="nao ha mundo guardado com o nome 'nenhum'"):
        saved_world(InMemorySocietyStore(), "nenhum")


def test_the_record_keeps_question_answer_and_sources(loop: SocialLoop) -> None:
    record = of(loop, "mae").as_record()
    assert record["agent"] == "mae"
    assert isinstance(record["answers"], list)
    assert record["answers"][1]["sources"]
