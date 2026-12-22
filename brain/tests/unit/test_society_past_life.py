"""The older brain's memory as a tool only the mother may use, and her old feelings as one
memory to start with: read-only, judged and logged, never a second emotional state."""

from datetime import date
from pathlib import Path

import pytest

from src.application.society.founding_agents import remembering_old_feelings
from src.application.society.garden_scene import at, build_loop
from src.application.society.social_loop import SocialLoop
from src.domain.discovery import Discovery
from src.domain.feelings.baseline import Baseline
from src.domain.feelings.bond import Bond
from src.domain.feelings.emotion import Emotion, EmotionalState
from src.domain.feelings.emotional_life import EmotionalSnapshot
from src.domain.feelings.mood import Mood
from src.domain.feelings.needs import Needs
from src.domain.society.audit import Stage
from src.domain.society.episode import MemorySource
from src.domain.society.garden_map import FENCE, GARDEN
from src.domain.society.past_life import best_matches
from src.domain.society.world_event import EventKind, WorldEvent
from src.infrastructure.json_emotional_memory import JsonEmotionalMemory
from src.infrastructure.markdown_discovery_repository import MarkdownDiscoveryRepository
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_past_life import OldBrainPastLife, old_feelings
from src.infrastructure.society_sheets import read_sheets

SEED = 7
OLD_FENCE = "no cerebro antigo pesquisei cercas de jardim (cercas)"


class RecordingPastLife:
    """Answers every cue with the same past, and remembers who asked what."""

    def __init__(self, lived: list[str]) -> None:
        self.lived = lived
        self.cues: list[str] = []

    def recall(self, cue: str, limit: int) -> list[str]:
        self.cues.append(cue)
        return self.lived[:limit]


def fence_opened(number: int) -> WorldEvent:
    return WorldEvent(
        f"f{number}", EventKind.FENCE_OPENED, "world", FENCE, at(1, 9), "a cerca abriu"
    )


@pytest.fixture
def past() -> RecordingPastLife:
    return RecordingPastLife([OLD_FENCE])


@pytest.fixture
def garden(past: RecordingPastLife) -> tuple[SocialLoop, InMemoryAuditTrail]:
    trail = InMemoryAuditTrail()
    return build_loop(SEED, trail, read_sheets(), past_life=past), trail


def history_of(loop: SocialLoop, agent: str) -> list[str]:
    memories = loop.society.memories[agent].all()
    return [e.summary for e in memories if e.source is MemorySource.HISTORY]


def test_words_find_the_past_by_shared_roots_without_accents() -> None:
    lived = ["pesquisei borboletas", OLD_FENCE, "desenhei a cerca e o predador"]

    assert best_matches("o predador perto da cérca", lived, 5) == [
        "desenhei a cerca e o predador",
        OLD_FENCE,
    ]


def test_nothing_in_common_finds_nothing() -> None:
    assert best_matches("o tempo passa", [OLD_FENCE], 5) == []


def test_what_matters_sends_the_mother_to_her_past(
    garden: tuple[SocialLoop, InMemoryAuditTrail],
) -> None:
    loop, _ = garden

    loop.handle(fence_opened(1))

    assert OLD_FENCE in history_of(loop, "mae")


def test_only_the_mother_may_recall_the_older_brain(
    garden: tuple[SocialLoop, InMemoryAuditTrail], past: RecordingPastLife
) -> None:
    loop, trail = garden

    loop.handle(fence_opened(1))

    consulted = {e.agent for e in trail.entries if e.text.startswith("tenta recall_past")}
    others = {a for a in loop.society.memories if a != "mae" and history_of(loop, a)}
    assert (consulted, others, past.cues) == ({"mae"}, set(), ["a cerca abriu"])


def test_the_tool_is_judged_and_logged_like_any_action(
    garden: tuple[SocialLoop, InMemoryAuditTrail],
) -> None:
    loop, trail = garden

    loop.handle(fence_opened(1))

    stages = [e.stage for e in trail.entries if e.agent == "mae"]
    start = stages.index(Stage.ACTION)
    assert stages[start : start + 4] == [Stage.ACTION, Stage.VERDICT, Stage.MEMORY, Stage.RESULT]


def test_the_same_past_is_not_remembered_twice(
    garden: tuple[SocialLoop, InMemoryAuditTrail],
) -> None:
    loop, _ = garden

    loop.handle(fence_opened(1))
    loop.handle(fence_opened(2))

    assert history_of(loop, "mae").count(OLD_FENCE) == 1


def test_small_steps_do_not_send_her_to_the_past(
    garden: tuple[SocialLoop, InMemoryAuditTrail], past: RecordingPastLife
) -> None:
    loop, _ = garden

    loop.handle(WorldEvent("m1", EventKind.ENTERED_AREA, "filhote", GARDEN, at(1, 8), "andou"))

    assert past.cues == []


def test_her_discoveries_are_found_by_words(tmp_path: Path) -> None:
    MarkdownDiscoveryRepository(tmp_path).save(
        Discovery("Cercas de jardim", "cercas", "como cercas protegem", (), date(2026, 5, 1))
    )

    found = OldBrainPastLife(tmp_path).recall("a cerca abriu", 2)

    assert found == ["no cerebro antigo pesquisei Cercas de jardim (cercas)"]


def test_no_discoveries_folder_means_no_past(tmp_path: Path) -> None:
    assert OldBrainPastLife(tmp_path / "nao existe").recall("a cerca abriu", 2) == []


def snapshot(emotions: dict[Emotion, float]) -> EmotionalSnapshot:
    return EmotionalSnapshot(
        EmotionalState(emotions), Needs({}), Mood(), Baseline(), Bond(), 1_800_000_000.0
    )


def test_her_last_feelings_become_one_sentence_and_the_file_is_left_untouched(
    tmp_path: Path,
) -> None:
    feelings_file = tmp_path / "feelings.json"
    JsonEmotionalMemory(feelings_file).save(
        snapshot({Emotion.CURIOSITY: 0.8, Emotion.LONELINESS: 0.5, Emotion.BOREDOM: 0.1})
    )
    before = feelings_file.read_bytes()

    sentence = old_feelings(feelings_file)

    assert (sentence, feelings_file.read_bytes()) == (
        "no cerebro antigo eu andava curiosa e sozinha",
        before,
    )


def test_no_feelings_file_means_no_feelings_memory(tmp_path: Path) -> None:
    assert old_feelings(tmp_path / "feelings.json") is None


def test_only_who_may_recall_the_past_starts_with_the_old_feelings() -> None:
    sheets = remembering_old_feelings(read_sheets(), "no cerebro antigo eu andava curiosa")

    remembering = {
        s.agent_id
        for s in sheets
        if any(m.summary == "no cerebro antigo eu andava curiosa" for m in s.starting_memories)
    }
    assert remembering == {"mae"}


def test_an_unreadable_discovery_leaves_her_without_the_past_instead_of_failing(
    tmp_path: Path,
) -> None:
    (tmp_path / "2026-05-01-cercas.md").write_bytes(b"\xff\xfe# cerca")

    assert OldBrainPastLife(tmp_path).recall("a cerca abriu", 2) == []
