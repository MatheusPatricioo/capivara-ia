"""The source reviewer agent: a second model, with its own instructions, that checks the
researcher's discovery against the pages she cited before it is saved.

It does not give an opinion. Like the eval judge, it lists the factual claims and copies,
for each one, the words of the sources that support it; the code then checks that every
quote really is in the sources. An opinion is easy to fake, a quote is not.
"""

from pydantic import BaseModel, ValidationError

from src.domain.discovery import Discovery
from src.domain.evidence import quote_is_in
from src.domain.language_model import (
    ChatMessage,
    LanguageModelError,
    Role,
    StructuredLanguageModel,
)
from src.domain.review import ReviewUnavailableError, ReviewVerdict

# The claim comes before the quote: the model states the claim first and then has to find
# where the sources say it.
REVIEW_SCHEMA: dict[str, object] = {
    "type": "object",
    "properties": {
        "claims": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "claim": {"type": "string"},
                    "quote": {
                        "type": "string",
                        "description": "The exact words of the sources that support it, or ''.",
                    },
                },
                "required": ["claim", "quote"],
            },
        },
    },
    "required": ["claims"],
}


class _ClaimData(BaseModel):
    claim: str
    quote: str


class _ReviewData(BaseModel):
    claims: list[_ClaimData]


class LlmSourceReviewer:
    def __init__(self, language_model: StructuredLanguageModel, instructions: str) -> None:
        self._language_model = language_model
        self._instructions = instructions

    def review(self, discovery: Discovery, evidence: str) -> ReviewVerdict:
        messages = [
            ChatMessage(role=Role.SYSTEM, content=self._instructions),
            ChatMessage(role=Role.USER, content=_case(discovery, evidence)),
        ]
        try:
            reply = self._language_model.complete_json(messages, REVIEW_SCHEMA)
            review_data = _ReviewData.model_validate(reply.data)
        except (LanguageModelError, ValidationError) as error:
            raise ReviewUnavailableError(f"the reviewer gave no verdict: {error}") from error
        supported = sum(quote_is_in(item.quote, evidence) for item in review_data.claims)
        unsupported = tuple(
            item.claim for item in review_data.claims if not quote_is_in(item.quote, evidence)
        )
        return ReviewVerdict(supported, unsupported)


def _case(discovery: Discovery, evidence: str) -> str:
    return (
        f"SOURCES:\n{evidence or '(no sources)'}\n\n"
        f"DISCOVERY:\nTitle: {discovery.title}\nTopic: {discovery.topic}\n"
        f"Summary: {discovery.summary}"
    )
