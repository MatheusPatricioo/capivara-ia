from collections.abc import Sequence
from datetime import date, datetime
from pathlib import Path

import pytest

from src.application.conversation import Conversation
from src.application.diary_keeper import DiaryKeeper
from src.application.repeated_suggestions import RepeatedSuggestions
from src.application.solve_problem import SolveProblem
from src.application.tools.report_problem_tool import ReportProblemTool
from src.domain.language_model import ChatMessage, Role, ToolCall, ToolDefinition
from src.infrastructure.latest_world_inventory import LatestWorldInventory
from src.infrastructure.markdown_suggestion_repository import MarkdownSuggestionRepository
from src.infrastructure.websocket_body import WebSocketBody
from src.infrastructure.world_messages import (
    GoToMessage,
    InventoryThing,
    WorldInventoryMessage,
    WorldMessage,
)
from tests.fakes.in_memory_diary import InMemoryDiary
from tests.fakes.in_memory_discovery_memory import WordCountEmbedder

SYSTEM_PROMPT = "You are a curious capybara."
INNER_VOICE = "O que você quer fazer agora?"
FINAL_ANSWER = "Pronto, resolvi o que deu."
TODAY = date(2026, 12, 7)
NOW = datetime(2026, 12, 7, 20, 30)
EXPECTED_SUGGESTION_FILE = "2026-12-07-uma-fogueira-perto-da-casinha.md"
WORLD_INVENTORY = WorldInventoryMessage(
    things=[
        InventoryThing(thing="pond", meets=["thirst", "cooling_off"]),
        InventoryThing(thing="gazebo", meets=["shelter_from_rain", "shade"]),
    ]
)
COLD = ToolCall(
    name="report_problem",
    arguments={
        "need": "warmth",
        "description": "Estou com frio e a noite está chegando",
        "wish": "Uma fogueira perto da casinha",
    },
)
THIRST = ToolCall(
    name="report_problem",
    arguments={
        "need": "thirst",
        "description": "Estou com sede depois de andar tanto",
        "wish": "Um bebedouro",
    },
)


class ScriptedLanguageModel:
    """Reports one problem, then answers."""

    def __init__(self, problem: ToolCall) -> None:
        self._replies = iter(
            [
                ChatMessage(Role.ASSISTANT, "", tool_calls=(problem,)),
                ChatMessage(Role.ASSISTANT, FINAL_ANSWER),
            ]
        )
        self.received_histories: list[list[ChatMessage]] = []

    def chat(
        self, messages: list[ChatMessage], tools: Sequence[ToolDefinition] = ()
    ) -> ChatMessage:
        self.received_histories.append(messages)
        return next(self._replies)


class RecordingBroadcaster:
    def __init__(self) -> None:
        self.sent: list[WorldMessage] = []

    def broadcast(self, message: WorldMessage, remember: bool = False) -> None:
        self.sent.append(message)


@pytest.fixture
def broadcaster() -> RecordingBroadcaster:
    return RecordingBroadcaster()


@pytest.fixture
def diary() -> InMemoryDiary:
    return InMemoryDiary()


@pytest.fixture
def report_problem_tool(
    tmp_path: Path, broadcaster: RecordingBroadcaster, diary: InMemoryDiary
) -> ReportProblemTool:
    """The same wiring as live_capybara, with fakes for the socket, diary and embeddings."""
    inventory = LatestWorldInventory()
    inventory.update(WORLD_INVENTORY)
    suggestions = MarkdownSuggestionRepository(tmp_path)
    solver = SolveProblem(
        inventory,
        WebSocketBody(broadcaster),
        DiaryKeeper(diary, now=lambda: NOW),
        suggestions,
        RepeatedSuggestions(suggestions, WordCountEmbedder(["fogueira", "casinha"]), 0.80),
        today=lambda: TODAY,
    )
    return ReportProblemTool(solver, inventory)


def talk(tool: ReportProblemTool, problem: ToolCall) -> ScriptedLanguageModel:
    language_model = ScriptedLanguageModel(problem)
    Conversation(language_model, SYSTEM_PROMPT, tools=[tool]).send(INNER_VOICE)
    return language_model


def diary_texts(diary: InMemoryDiary) -> list[str]:
    return [entry.text for day in diary.recent_days(limit=7) for entry in day.entries]


def test_asks_for_an_improvement_when_her_world_has_nothing_for_the_problem(
    report_problem_tool: ReportProblemTool, tmp_path: Path
) -> None:
    talk(report_problem_tool, COLD)

    content = (tmp_path / "sugestoes" / EXPECTED_SUGGESTION_FILE).read_text(encoding="utf-8")
    assert "- **Nasceu do problema:** Estou com frio e a noite está chegando" in content


def test_writes_the_unsolved_problem_in_her_diary(
    report_problem_tool: ReportProblemTool, diary: InMemoryDiary
) -> None:
    talk(report_problem_tool, COLD)

    assert diary_texts(diary) == [
        "Estou com frio e a noite está chegando. Procurei pelo meu mundo e não achei nada "
        "que ajudasse. Pedi ao meu criador: Uma fogueira perto da casinha."
    ]


def test_walks_to_the_thing_that_solves_the_problem(
    report_problem_tool: ReportProblemTool, broadcaster: RecordingBroadcaster
) -> None:
    talk(report_problem_tool, THIRST)

    assert broadcaster.sent == [GoToMessage(point="pond")]


def test_asks_for_nothing_when_her_world_solves_the_problem(
    report_problem_tool: ReportProblemTool, tmp_path: Path, diary: InMemoryDiary
) -> None:
    talk(report_problem_tool, THIRST)

    assert not (tmp_path / "sugestoes").exists()
    assert diary_texts(diary) == []


def test_tells_the_model_what_happened(report_problem_tool: ReportProblemTool) -> None:
    language_model = talk(report_problem_tool, COLD)

    tool_result = language_model.received_histories[1][-1]
    assert tool_result.tool_name == "report_problem"
    assert "asked your creator" in tool_result.content
