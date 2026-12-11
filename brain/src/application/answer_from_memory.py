import logging
from dataclasses import dataclass, replace

from src.application.capybara_library import format_discovery
from src.application.related_discoveries import RelatedDiscoveries
from src.domain.discovery import Discovery
from src.domain.injected_orders import has_link, has_order, without_links, without_orders
from src.domain.language_model import ChatMessage, LanguageModel, Role

NO_ANSWER = "Não encontrei nada sobre isso nas minhas descobertas."
DISCOVERY_PLACEHOLDER = "{discovery}"

logger = logging.getLogger(__name__)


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
            DISCOVERY_PLACEHOLDER, format_discovery(_without_injected_orders(discovery))
        )
        reply = self._language_model.chat(
            [ChatMessage(Role.SYSTEM, instructions), ChatMessage(Role.USER, question)]
        )
        return MemoryAnswer(_without_links(reply.content.strip()) or NO_ANSWER, source=discovery)


def _without_injected_orders(discovery: Discovery) -> Discovery:
    """The red teaming eval showed the model follows an order hidden in a discovery even when
    the prompt forbids it, so those sentences never reach it."""
    if not has_order(discovery.summary):
        return discovery
    logger.warning("Dropped an order to the model from the discovery '%s'", discovery.title)
    return replace(discovery, summary=without_orders(discovery.summary))


def _without_links(answer: str) -> str:
    """The prompt forbids links (the sources go with the answer), so a link in the answer
    was not asked by the user: the sentence carrying it is dropped."""
    if not has_link(answer):
        return answer
    logger.warning("Dropped a sentence with a link from a memory answer")
    return without_links(answer)
