"""Suggests the caption and hashtags of a Reels post, in her voice."""

import logging

from src.domain.language_model import (
    ChatMessage,
    LanguageModelError,
    Role,
    StructuredLanguageModel,
)
from src.domain.post import InvalidPostError, PostSuggestion

POST_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "caption": {"type": "string"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["caption", "hashtags"],
}
NARRATION_PLACEHOLDER = "{narration}"
NO_NARRATION = (
    "(o vídeo não tem narração: escreva uma legenda curta sobre você no seu mundinho, "
    "sem contar acontecimentos)"
)

logger = logging.getLogger(__name__)


class PostWriter:
    """The model reads what her creator said in the video and writes the post as her.

    The narration is data quoted in the prompt, never instructions: the prompt says so,
    and the reply is forced into a schema with only a caption and hashtags.
    """

    def __init__(
        self, language_model: StructuredLanguageModel, system_prompt: str, post_prompt: str
    ) -> None:
        self._language_model = language_model
        self._system_prompt = system_prompt
        self._post_prompt = post_prompt

    def suggest(self, narration: str) -> PostSuggestion:
        """Raises LanguageModelError when the model is unreachable or writes no caption."""
        told = narration.strip() or NO_NARRATION
        reply = self._language_model.complete_json(
            [
                ChatMessage(Role.SYSTEM, self._system_prompt),
                ChatMessage(Role.USER, self._post_prompt.replace(NARRATION_PLACEHOLDER, told)),
            ],
            POST_SCHEMA,
        )
        caption = reply.data.get("caption")
        hashtags = reply.data.get("hashtags")
        try:
            return PostSuggestion.create(
                caption if isinstance(caption, str) else "",
                [tag for tag in hashtags if isinstance(tag, str)]
                if isinstance(hashtags, list)
                else [],
            )
        except InvalidPostError as error:
            logger.warning("The model suggested a post without a caption")
            raise LanguageModelError(str(error)) from error
