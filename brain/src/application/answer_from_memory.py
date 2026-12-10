from dataclasses import dataclass

from src.application.capybara_library import format_discovery
from src.application.related_discoveries import RelatedDiscoveries
from src.domain.discovery import Discovery
from src.domain.language_model import ChatMessage, LanguageModel, Role

NO_ANSWER = "Não encontrei nada sobre isso nas minhas descobertas."
DISCOVERY_PLACEHOLDER = "{discovery}"


@dataclass(frozen=True)
class MemoryAnswer:
    text: str
    source: Discovery | None
    """The discovery the answer comes from; None when no saved discovery is about it."""


class AnswerFromMemory:
    """Answers a question from the capybara's discoveries, citing the one it used.

    The existing RAG pipeline (hybrid search + RRF + rerank) decides which discovery is
    really about the question, or none. Only then the model writes the answer, from that
    discovery alone: with none, it says it does not know, without calling the model.
    """

    def __init__(
        self,
        related: RelatedDiscoveries,
        language_model: LanguageModel,
        instructions_template: str,
    ) -> None:
        self._related = related
        self._language_model = language_model
        self._instructions_template = instructions_template

    def answer(self, question: str) -> MemoryAnswer:
        """Raises DiscoveryMemoryError (memory offline) or LanguageModelError (model down).

        A rerank failure is not raised: RelatedDiscoveries logs it and finds nothing, so the
        answer is NO_ANSWER, as in the inner voice.
        """
        discovery = self._related.closest_to(question)
        if discovery is None:
            return MemoryAnswer(NO_ANSWER, source=None)
        instructions = self._instructions_template.replace(
            DISCOVERY_PLACEHOLDER, format_discovery(discovery)
        )
        reply = self._language_model.chat(
            [ChatMessage(Role.SYSTEM, instructions), ChatMessage(Role.USER, question)]
        )
        return MemoryAnswer(reply.content.strip(), source=discovery)
