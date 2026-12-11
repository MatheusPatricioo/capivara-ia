"""The HTTP API over the RAG pipeline: POST /ask and GET /health."""

from collections.abc import Sequence
from datetime import date

import pytest
from fastapi.testclient import TestClient

from src.application.answer_from_memory import NO_ANSWER, AnswerFromMemory
from src.application.related_discoveries import RelatedDiscoveries
from src.application.related_memory_chooser import RelatedMemoryChooser
from src.domain.discovery import Discovery
from src.domain.discovery_memory import (
    DiscoveryMemory,
    DiscoveryMemoryError,
    RememberedDiscovery,
)
from src.domain.language_model import (
    ChatMessage,
    LanguageModelError,
    Role,
    StructuredReply,
    ToolDefinition,
)
from src.infrastructure.rag_api import build_rag_api
from tests.fakes.in_memory_discovery_memory import InMemoryDiscoveryMemory, WordCountEmbedder

FIREFLIES = Discovery(
    "Vaga-lumes",
    "insetos",
    "Vaga-lumes brilham por bioluminescência.",
    ("https://pt.wikipedia.org/wiki/Vaga-lume",),
    date(2026, 11, 23),
)
FIREFLIES_ANSWER = "Eles brilham por bioluminescência, uma reação química."


class RerankingModel:
    """Picks the first candidate whose title is in the question, and answers fixed text."""

    def complete_json(
        self, messages: list[ChatMessage], schema: dict[str, object]
    ) -> StructuredReply:
        question = messages[-1].content.lower()
        return StructuredReply({"choice": "1" if "vaga-lumes" in question else "nenhuma"})

    def chat(
        self, messages: list[ChatMessage], tools: Sequence[ToolDefinition] = ()
    ) -> ChatMessage:
        return ChatMessage(Role.ASSISTANT, FIREFLIES_ANSWER)


class OfflineModel(RerankingModel):
    def chat(
        self, messages: list[ChatMessage], tools: Sequence[ToolDefinition] = ()
    ) -> ChatMessage:
        raise LanguageModelError("Ollama is offline")


class OfflineMemory:
    def remember(self, file_name: str, discovery: Discovery) -> None:
        raise DiscoveryMemoryError("database offline")

    def recall(self, text: str, limit: int) -> list[RememberedDiscovery]:
        raise DiscoveryMemoryError("database offline")


def client_for(memory: DiscoveryMemory, model: RerankingModel) -> TestClient:
    related = RelatedDiscoveries(
        memory,
        min_similarity=0.1,
        chooser=RelatedMemoryChooser(model, "{candidates}"),
    )
    return TestClient(build_rag_api(AnswerFromMemory(related, model, "{discovery}")))


@pytest.fixture
def client() -> TestClient:
    memory = InMemoryDiscoveryMemory(WordCountEmbedder(["vaga-lumes", "brilham", "lua"]))
    memory.remember("2026-11-23-vaga-lumes.md", FIREFLIES)
    return client_for(memory, RerankingModel())


def test_answers_a_question_about_a_saved_discovery(client: TestClient) -> None:
    response = client.post("/ask", json={"question": "Por que os vaga-lumes brilham?"})

    assert response.status_code == 200
    assert response.json()["answer"] == FIREFLIES_ANSWER


def test_cites_the_discovery_and_its_links(client: TestClient) -> None:
    response = client.post("/ask", json={"question": "Por que os vaga-lumes brilham?"})

    assert response.json()["sources"] == [
        {
            "title": "Vaga-lumes",
            "topic": "insetos",
            "discovered_on": "2026-11-23",
            "links": ["https://pt.wikipedia.org/wiki/Vaga-lume"],
        }
    ]


def test_a_question_with_no_answer_in_memory_has_no_sources(client: TestClient) -> None:
    response = client.post("/ask", json={"question": "Por que a lua brilha?"})

    assert response.status_code == 200
    assert response.json() == {"answer": NO_ANSWER, "sources": []}


def test_refuses_a_blank_question(client: TestClient) -> None:
    response = client.post("/ask", json={"question": "   "})

    assert response.status_code == 422


def test_refuses_a_question_too_long(client: TestClient) -> None:
    response = client.post("/ask", json={"question": "a" * 501})

    assert response.status_code == 422


def test_an_offline_memory_answers_service_unavailable() -> None:
    client = client_for(OfflineMemory(), RerankingModel())

    response = client.post("/ask", json={"question": "Por que os vaga-lumes brilham?"})

    assert response.status_code == 503


def test_an_offline_model_answers_service_unavailable() -> None:
    memory = InMemoryDiscoveryMemory(WordCountEmbedder(["vaga-lumes"]))
    memory.remember("2026-11-23-vaga-lumes.md", FIREFLIES)
    client = client_for(memory, OfflineModel())

    response = client.post("/ask", json={"question": "Por que os vaga-lumes brilham?"})

    assert response.status_code == 503


def test_health_answers_ok(client: TestClient) -> None:
    response = client.get("/health")

    assert response.json() == {"status": "ok"}
