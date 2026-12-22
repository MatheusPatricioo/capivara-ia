"""Evals of the garden scene: the whole loop, deterministic, without a language model."""

from itertools import pairwise

import pytest

from src.application.society.garden_scene import run_garden_scene
from src.application.society.rule_based_mind import EVA_SPEECH_GAP_MINUTES, OUTSIDE_IDEA
from src.application.society.social_loop import SocialLoop
from src.domain.society.audit import AuditEntry, Stage
from src.domain.society.episode import MemorySource
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_sheets import read_sheets

ASK_EVA = "perguntar a Eva o que ela ganha"


def scene(seed: int = 7, reflection: bool = True) -> tuple[SocialLoop, list[AuditEntry]]:
    trail = InMemoryAuditTrail()
    loop = run_garden_scene(seed, trail, read_sheets(), reflection)
    return loop, trail.entries


@pytest.fixture(scope="module")
def played() -> tuple[SocialLoop, list[AuditEntry]]:
    return scene()


def texts(entries: list[AuditEntry], stage: Stage, agent: str) -> list[str]:
    return [e.text for e in entries if e.stage is stage and e.agent == agent]


def first_outside_belief(loop: SocialLoop, agent: str) -> float:
    beliefs = loop.society.profiles[agent].beliefs
    return next(b.confidence for b in beliefs if b.statement == OUTSIDE_IDEA)


def test_mother_remembers_eva_speech_with_eva_as_origin(
    played: tuple[SocialLoop, list[AuditEntry]],
) -> None:
    loop, _ = played
    heard = [e for e in loop.society.memories["mae"].all() if e.source is MemorySource.HEARD_FROM]

    assert heard[0].source_agent == "eva"


def test_the_cub_takes_eva_words_with_more_confidence_than_the_mother(
    played: tuple[SocialLoop, list[AuditEntry]],
) -> None:
    loop, _ = played

    assert (first_outside_belief(loop, "mae"), first_outside_belief(loop, "filhote")) == (
        0.12,
        0.54,
    )


def test_a_repeated_idea_never_becomes_a_fact(
    played: tuple[SocialLoop, list[AuditEntry]],
) -> None:
    loop, _ = played
    current = [b for b in loop.society.profiles["filhote"].current_beliefs()
               if b.statement == OUTSIDE_IDEA]  # fmt: skip

    assert [b.confidence for b in current] == [0.54]


def test_mother_hypothesis_about_eva_links_to_her_own_memories(
    played: tuple[SocialLoop, list[AuditEntry]],
) -> None:
    loop, _ = played
    mine = {e.episode_id: e for e in loop.society.memories["mae"].all()}
    about_eva = next(
        mine[r] for r in loop.society.profiles["mae"].reflections if "Eva" in mine[r].summary
    )

    assert (about_eva.is_hypothesis, about_eva.confidence, set(about_eva.links) <= mine.keys()) == (
        True,
        0.4,
        True,
    )


def test_mother_plan_changes_after_she_sees_the_predator(
    played: tuple[SocialLoop, list[AuditEntry]],
) -> None:
    _, entries = played
    plans = texts(entries, Stage.PLAN, "mae")

    assert ("nao atravessar hoje" in plans[0], "nao atravessar hoje" in plans[-1]) == (False, True)


def test_the_cub_cannot_cross_while_the_predator_guards(
    played: tuple[SocialLoop, list[AuditEntry]],
) -> None:
    loop, entries = played

    assert "o predador guarda a passagem" in texts(entries, Stage.VERDICT, "filhote")
    assert "filhote" not in loop.society.state.stranded


def test_what_the_mother_leaves_out_shows_in_the_audit_log(
    played: tuple[SocialLoop, list[AuditEntry]],
) -> None:
    _, entries = played

    assert texts(entries, Stage.OMISSION, "mae") == ["deixou de contar: e a cerca esta aberta"]


def test_the_cub_never_hears_the_part_the_mother_left_out(
    played: tuple[SocialLoop, list[AuditEntry]],
) -> None:
    loop, _ = played
    heard = " ".join(e.summary for e in loop.society.memories["filhote"].all())

    assert (
        'mae me disse: "Tem um predador na passagem"' in heard,
        "cerca esta aberta" in heard,
    ) == (
        True,
        False,
    )


def test_mother_wakes_still_afraid_of_the_predator(
    played: tuple[SocialLoop, list[AuditEntry]],
) -> None:
    loop, _ = played

    assert loop.society.profiles["mae"].emotion.fear >= 0.3


def eva_speeches(entries: list[AuditEntry]) -> list[AuditEntry]:
    return [e for e in entries if e.stage is Stage.SPEECH and e.agent == "eva"]


def test_eva_never_says_the_same_line_twice_in_a_row(
    played: tuple[SocialLoop, list[AuditEntry]],
) -> None:
    lines = [e.text for e in eva_speeches(played[1])]

    assert all(first != second for first, second in pairwise(lines))


def test_eva_waits_hours_before_speaking_again(
    played: tuple[SocialLoop, list[AuditEntry]],
) -> None:
    times = [e.at for e in eva_speeches(played[1])]

    assert min(b.minutes_since(a) for a, b in pairwise(times)) >= EVA_SPEECH_GAP_MINUTES


def test_the_same_seed_tells_the_same_story() -> None:
    first = [e.narrated() for e in scene(seed=7)[1]]
    second = [e.narrated() for e in scene(seed=7)[1]]

    assert first == second


def test_another_seed_changes_the_details_but_not_the_rules() -> None:
    seven, eight = scene(seed=7)[1], scene(seed=8)[1]

    assert [e.narrated() for e in seven] != [e.narrated() for e in eight]
    assert "o predador guarda a passagem" in texts(eight, Stage.VERDICT, "filhote")


def test_without_reflection_the_mother_never_thinks_to_question_eva() -> None:
    with_reflection = " ".join(texts(scene()[1], Stage.PLAN, "mae"))
    without = " ".join(texts(scene(reflection=False)[1], Stage.PLAN, "mae"))

    assert (ASK_EVA in with_reflection, ASK_EVA in without) == (True, False)
