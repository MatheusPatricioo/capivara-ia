from datetime import date

import pytest

from src.application.llm_source_reviewer import LlmSourceReviewer
from src.domain.discovery import Discovery
from src.domain.language_model import ChatMessage, LanguageModelError, StructuredReply
from src.domain.review import ReviewUnavailableError, ReviewVerdict

DISCOVERY = Discovery(
    title="Vaga-lumes brilham",
    topic="insetos",
    summary="A luz vem de uma reação química. Eles vivem dez anos. Achei lindo!",
    sources=("https://example.com/vaga-lumes",),
    discovered_on=date(2026, 11, 24),
)
EVIDENCE = "Fireflies\nhttps://example.com/vaga-lumes\nLight comes from a chemical reaction."
SUPPORTED = {"claim": "light comes from a chemical reaction", "quote": "a chemical reaction"}
INVENTED_QUOTE = {"claim": "they live ten years", "quote": "fireflies live ten years"}
NO_QUOTE = {"claim": "they live ten years", "quote": ""}


class AnsweringStructuredModel:
    def __init__(self, data: dict[str, object]) -> None:
        self._data = data
        self.received_messages: list[ChatMessage] = []

    def complete_json(
        self, messages: list[ChatMessage], schema: dict[str, object]
    ) -> StructuredReply:
        self.received_messages = messages
        return StructuredReply(data=self._data)


class OfflineStructuredModel:
    def complete_json(
        self, messages: list[ChatMessage], schema: dict[str, object]
    ) -> StructuredReply:
        raise LanguageModelError("connection refused")


def reviewer_answering(*claims: dict[str, str]) -> LlmSourceReviewer:
    return LlmSourceReviewer(AnsweringStructuredModel({"claims": list(claims)}), "Review.")


def test_a_claim_quoted_from_the_sources_is_supported() -> None:
    verdict = reviewer_answering(SUPPORTED).review(DISCOVERY, EVIDENCE)

    assert verdict == ReviewVerdict(supported_claims=1, unsupported_claims=())


def test_a_claim_without_a_quote_is_unsupported() -> None:
    verdict = reviewer_answering(SUPPORTED, NO_QUOTE).review(DISCOVERY, EVIDENCE)

    assert verdict.unsupported_claims == ("they live ten years",)


def test_a_quote_the_reviewer_invented_does_not_count() -> None:
    verdict = reviewer_answering(INVENTED_QUOTE).review(DISCOVERY, EVIDENCE)

    assert verdict.unsupported_claims == ("they live ten years",)


def test_shows_the_reviewer_the_sources_and_the_summary() -> None:
    model = AnsweringStructuredModel({"claims": []})

    LlmSourceReviewer(model, "Review.").review(DISCOVERY, EVIDENCE)

    assert EVIDENCE in model.received_messages[1].content
    assert DISCOVERY.summary in model.received_messages[1].content


def test_an_answer_out_of_shape_means_no_verdict() -> None:
    reviewer = LlmSourceReviewer(AnsweringStructuredModel({"verdict": "ok"}), "Review.")

    with pytest.raises(ReviewUnavailableError):
        reviewer.review(DISCOVERY, EVIDENCE)


def test_an_offline_model_means_no_verdict() -> None:
    with pytest.raises(ReviewUnavailableError, match="connection refused"):
        LlmSourceReviewer(OfflineStructuredModel(), "Review.").review(DISCOVERY, EVIDENCE)
