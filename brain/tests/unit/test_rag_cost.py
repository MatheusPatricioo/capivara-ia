"""RAG cost meter: each step is timed once and keeps the tokens the models report."""

from collections.abc import Sequence
from datetime import date

from src.domain.discovery import Discovery
from src.domain.discovery_memory import RememberedDiscovery
from src.domain.language_model import (
    ChatMessage,
    Role,
    StructuredReply,
    TokenUsage,
    ToolDefinition,
)
from src.domain.text_embedding import Embedding
from src.evals.eval_report import ReportHeader, render_report
from src.evals.rag_cost import (
    EMBEDDING,
    GENERATION,
    RERANK,
    SEARCH,
    CostSummary,
    MeteredEmbedder,
    MeteredMemory,
    MeteredModel,
    StageMeter,
    StageSample,
)

FIREFLIES = Discovery(
    "Vaga-lumes", "insetos", "Brilham.", ("https://a.example",), date(2026, 12, 11)
)


class CountingEmbedder:
    def __init__(self) -> None:
        self.read_token_count = 0

    def embed(self, texts: Sequence[str]) -> list[Embedding]:
        self.read_token_count += 5 * len(texts)
        return [(1.0, 0.0) for _ in texts]


class EmbeddingMemory:
    """Embeds the question before searching, like the real memory."""

    def __init__(self, embedder: MeteredEmbedder) -> None:
        self._embedder = embedder

    def remember(self, file_name: str, discovery: Discovery) -> None:
        raise AssertionError("only recall is expected")

    def recall(self, text: str, limit: int) -> list[RememberedDiscovery]:
        self._embedder.embed([text])
        return [RememberedDiscovery(FIREFLIES, 0.9)]


class ReportingModel:
    def chat(
        self, messages: list[ChatMessage], tools: Sequence[ToolDefinition] = ()
    ) -> ChatMessage:
        return ChatMessage(Role.ASSISTANT, "Brilham.", usage=TokenUsage(120, 30))

    def complete_json(
        self, messages: list[ChatMessage], schema: dict[str, object]
    ) -> StructuredReply:
        return StructuredReply({"choice": "1"}, usage=TokenUsage(300, 4))


def test_an_embedding_keeps_the_tokens_of_that_call() -> None:
    meter = StageMeter()
    counting = CountingEmbedder()
    MeteredEmbedder(counting, lambda: counting.read_token_count, meter).embed(["a", "b"])

    [sample] = meter.samples[EMBEDDING]

    assert sample.read_tokens == 10


def test_a_recall_counts_as_one_search_and_one_embedding() -> None:
    meter = StageMeter()
    counting = CountingEmbedder()
    embedder = MeteredEmbedder(counting, lambda: counting.read_token_count, meter)

    MeteredMemory(EmbeddingMemory(embedder), meter).recall("vaga-lumes", limit=5)

    assert (len(meter.samples[SEARCH]), len(meter.samples[EMBEDDING])) == (1, 1)


def test_the_rerank_keeps_the_tokens_read_and_written() -> None:
    meter = StageMeter()

    MeteredModel(ReportingModel(), RERANK, meter).complete_json([], {})

    [sample] = meter.samples[RERANK]
    assert (sample.read_tokens, sample.written_tokens) == (300, 4)


def test_the_generation_is_its_own_stage() -> None:
    meter = StageMeter()

    MeteredModel(ReportingModel(), GENERATION, meter).chat([])

    assert (len(meter.samples[GENERATION]), len(meter.samples[RERANK])) == (1, 0)


def test_the_summary_gives_each_stage_its_share_of_the_time() -> None:
    meter = StageMeter()
    meter.record(EMBEDDING, StageSample(1.0))
    meter.record(GENERATION, StageSample(3.0, 100, 20))
    meter.question_seconds.append(4.0)

    shares = {stage.stage: stage.share_of_time for stage in CostSummary.of(meter).stages}

    assert shares == {EMBEDDING: 0.25, GENERATION: 0.75}


def test_the_report_shows_the_tokens_of_each_stage() -> None:
    meter = StageMeter()
    meter.record(GENERATION, StageSample(2.0, 100, 20))
    meter.question_seconds.append(2.0)

    report = render_report(
        ReportHeader("Evals", "m", "e", 1), [], [], rag_cost=CostSummary.of(meter)
    )

    assert "| geração | 1 | 2.00 s | 2.00 s | 100 | 20 | 100% |" in report
