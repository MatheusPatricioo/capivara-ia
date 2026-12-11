"""Latency and tokens of each step of the RAG behind the API: embedding, search, rerank and
generation, measured on the real pipeline by thin wrappers around its parts.

The search time is the memory's recall minus the embedding it does first, so each step is
counted once.
"""

import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from statistics import mean, median, quantiles

from src.application.answer_from_memory import AnswerFromMemory
from src.application.metered_language_model import ChattingAndStructuredLanguageModel
from src.domain.discovery import Discovery
from src.domain.discovery_memory import DiscoveryMemory, RememberedDiscovery
from src.domain.language_model import (
    ChatMessage,
    StructuredReply,
    TokenUsage,
    ToolDefinition,
)
from src.domain.text_embedding import Embedding, TextEmbedder

EMBEDDING = "embedding"
SEARCH = "busca"
RERANK = "rerank"
GENERATION = "geração"
STAGES = (EMBEDDING, SEARCH, RERANK, GENERATION)


@dataclass(frozen=True)
class StageSample:
    seconds: float
    read_tokens: int = 0
    written_tokens: int = 0


@dataclass
class StageMeter:
    samples: dict[str, list[StageSample]] = field(
        default_factory=lambda: {stage: [] for stage in STAGES}
    )
    question_seconds: list[float] = field(default_factory=list)

    def record(self, stage: str, sample: StageSample) -> None:
        self.samples[stage].append(sample)

    def seconds_in(self, stage: str) -> float:
        return sum(sample.seconds for sample in self.samples[stage])

    def clear(self) -> None:
        for stage_samples in self.samples.values():
            stage_samples.clear()
        self.question_seconds.clear()


class MeteredEmbedder:
    """Times every embedding and counts its tokens with the embedder's own counter."""

    def __init__(
        self, embedder: TextEmbedder, read_token_count: Callable[[], int], meter: StageMeter
    ) -> None:
        self._embedder = embedder
        self._read_token_count = read_token_count
        self._meter = meter

    def embed(self, texts: Sequence[str]) -> list[Embedding]:
        tokens_before, started = self._read_token_count(), time.perf_counter()
        embeddings = self._embedder.embed(texts)
        seconds = time.perf_counter() - started
        read_tokens = self._read_token_count() - tokens_before
        self._meter.record(EMBEDDING, StageSample(seconds, read_tokens))
        return embeddings


class MeteredMemory:
    """Times the search: the recall, without the embedding of the question inside it."""

    def __init__(self, memory: DiscoveryMemory, meter: StageMeter) -> None:
        self._memory = memory
        self._meter = meter

    def remember(self, file_name: str, discovery: Discovery) -> None:
        self._memory.remember(file_name, discovery)

    def recall(self, text: str, limit: int) -> list[RememberedDiscovery]:
        embedding_before, started = self._meter.seconds_in(EMBEDDING), time.perf_counter()
        remembered = self._memory.recall(text, limit)
        embedding_seconds = self._meter.seconds_in(EMBEDDING) - embedding_before
        seconds = time.perf_counter() - started - embedding_seconds
        self._meter.record(SEARCH, StageSample(seconds))
        return remembered


class MeteredModel:
    """Times every model call of one stage (rerank or generation) and keeps its tokens."""

    def __init__(
        self, language_model: ChattingAndStructuredLanguageModel, stage: str, meter: StageMeter
    ) -> None:
        self._language_model = language_model
        self._stage = stage
        self._meter = meter

    def chat(
        self, messages: list[ChatMessage], tools: Sequence[ToolDefinition] = ()
    ) -> ChatMessage:
        started = time.perf_counter()
        reply = self._language_model.chat(messages, tools)
        self._record(time.perf_counter() - started, reply.usage)
        return reply

    def complete_json(
        self, messages: list[ChatMessage], schema: dict[str, object]
    ) -> StructuredReply:
        started = time.perf_counter()
        reply = self._language_model.complete_json(messages, schema)
        self._record(time.perf_counter() - started, reply.usage)
        return reply

    def _record(self, seconds: float, usage: TokenUsage | None) -> None:
        read_tokens, written_tokens = (usage.input_tokens, usage.output_tokens) if usage else (0, 0)
        self._meter.record(self._stage, StageSample(seconds, read_tokens, written_tokens))


def answer_and_time(
    answer_from_memory: AnswerFromMemory, questions: Sequence[str], meter: StageMeter
) -> None:
    """Asks every question as the API would, timing the whole answer too."""
    for question in questions:
        started = time.perf_counter()
        answer_from_memory.answer(question)
        meter.question_seconds.append(time.perf_counter() - started)


@dataclass(frozen=True)
class StageSummary:
    stage: str
    calls: int
    median_seconds: float
    p95_seconds: float
    mean_read_tokens: float
    mean_written_tokens: float
    share_of_time: float


@dataclass(frozen=True)
class CostSummary:
    stages: tuple[StageSummary, ...]
    questions: int
    median_question_seconds: float
    p95_question_seconds: float

    @classmethod
    def of(cls, meter: StageMeter) -> "CostSummary":
        total_seconds = sum(meter.seconds_in(stage) for stage in STAGES)
        stages = tuple(
            _summarize(stage, meter.samples[stage], total_seconds)
            for stage in STAGES
            if meter.samples[stage]
        )
        return cls(
            stages,
            len(meter.question_seconds),
            median(meter.question_seconds),
            _p95(meter.question_seconds),
        )


def _summarize(stage: str, samples: Sequence[StageSample], total_seconds: float) -> StageSummary:
    seconds = [sample.seconds for sample in samples]
    return StageSummary(
        stage,
        len(samples),
        median(seconds),
        _p95(seconds),
        mean(sample.read_tokens for sample in samples),
        mean(sample.written_tokens for sample in samples),
        sum(seconds) / total_seconds if total_seconds else 0.0,
    )


def _p95(values: Sequence[float]) -> float:
    """The 95th percentile; with a single value, that value."""
    if len(values) < 2:
        return values[0]
    return quantiles(values, n=20, method="inclusive")[18]
