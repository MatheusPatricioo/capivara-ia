"""AnswerFromMemory: the RAG pipeline picks the discovery, the model answers from it."""

from collections.abc import Sequence
from datetime import date

import pytest

from src.application.answer_from_memory import AnswerFromMemory
from src.application.related_discoveries import RelatedDiscoveries
from src.application.related_memory_chooser import RelatedMemoryChooser
from src.domain.discovery import Discovery
from src.domain.discovery_memory import DiscoveryMemoryError, RememberedDiscovery
from src.domain.language_model import (
    ChatMessage,
    LanguageModelError,
    Role,
    StructuredReply,
    ToolDefinition,
)

QUESTION = "Por que os vaga-lumes brilham?"
FIREFLIES = Discovery(
    "Vaga-lumes",
    "insetos",
    "Vaga-lumes brilham por uma reação química chamada bioluminescência.",
    ("https://pt.wikipedia.org/wiki/Vaga-lume",),
    date(2026, 11, 23),
)
INSTRUCTIONS = "Responda só com a descoberta:\n{discovery}"


class ScriptedMemory:
    def __init__(self, candidates: list[RememberedDiscovery]) -> None:
        self._candidates = candidates

    def remember(self, file_name: str, discovery: Discovery) -> None:
        raise AssertionError("only recall is expected")

    def recall(self, text: str, limit: int) -> list[RememberedDiscovery]:
        return self._candidates[:limit]


class OfflineMemory(ScriptedMemory):
    def recall(self, text: str, limit: int) -> list[RememberedDiscovery]:
        raise DiscoveryMemoryError("database offline")


class ScriptedModel:
    """Reranks with a fixed choice and answers with a fixed text, recording the chat."""

    def __init__(self, choice: str, answer: str = "Por bioluminescência.") -> None:
        self._choice = choice
        self._answer = answer
        self.chat_messages: list[ChatMessage] = []

    def complete_json(
        self, messages: list[ChatMessage], schema: dict[str, object]
    ) -> StructuredReply:
        return StructuredReply({"choice": self._choice})

    def chat(
        self, messages: list[ChatMessage], tools: Sequence[ToolDefinition] = ()
    ) -> ChatMessage:
        self.chat_messages = messages
        return ChatMessage(Role.ASSISTANT, f"  {self._answer}  ")


class SilentModel(ScriptedModel):
    def chat(
        self, messages: list[ChatMessage], tools: Sequence[ToolDefinition] = ()
    ) -> ChatMessage:
        raise LanguageModelError("Ollama is offline")


def answer_with(memory: ScriptedMemory, model: ScriptedModel) -> AnswerFromMemory:
    related = RelatedDiscoveries(
        memory, min_similarity=0.5, chooser=RelatedMemoryChooser(model, "{candidates}")
    )
    return AnswerFromMemory(related, model, INSTRUCTIONS)


@pytest.fixture
def memory() -> ScriptedMemory:
    return ScriptedMemory([RememberedDiscovery(FIREFLIES, 0.8)])


def test_answers_with_the_model_reply_trimmed(memory: ScriptedMemory) -> None:
    answer = answer_with(memory, ScriptedModel(choice="1")).answer(QUESTION)

    assert answer.text == "Por bioluminescência."


def test_cites_the_discovery_the_rerank_chose(memory: ScriptedMemory) -> None:
    answer = answer_with(memory, ScriptedModel(choice="1")).answer(QUESTION)

    assert answer.source == FIREFLIES


def test_shows_the_model_the_chosen_discovery_and_the_question(memory: ScriptedMemory) -> None:
    model = ScriptedModel(choice="1")

    answer_with(memory, model).answer(QUESTION)

    [instructions, question] = model.chat_messages
    assert FIREFLIES.summary in instructions.content
    assert question == ChatMessage(Role.USER, QUESTION)


def test_without_a_related_discovery_says_it_does_not_know(memory: ScriptedMemory) -> None:
    answer = answer_with(memory, ScriptedModel(choice="nenhuma")).answer(QUESTION)

    assert answer.source is None


def test_without_a_related_discovery_does_not_call_the_model(memory: ScriptedMemory) -> None:
    model = ScriptedModel(choice="nenhuma")

    answer_with(memory, model).answer(QUESTION)

    assert model.chat_messages == []


def test_an_offline_memory_raises() -> None:
    with pytest.raises(DiscoveryMemoryError):
        answer_with(OfflineMemory([]), ScriptedModel(choice="1")).answer(QUESTION)


def test_an_offline_model_raises(memory: ScriptedMemory) -> None:
    with pytest.raises(LanguageModelError):
        answer_with(memory, SilentModel(choice="1")).answer(QUESTION)
