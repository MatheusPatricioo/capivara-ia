"""HTTP API over the RAG pipeline: a question in, an answer with its sources out.

Run from brain/: python -m src.capybara_api (see docs/api.md).
"""

import asyncio
import logging
from datetime import date
from typing import Annotated

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints

from src.application.answer_from_memory import AnswerFromMemory, MemoryAnswer
from src.domain.discovery_memory import DiscoveryMemoryError
from src.domain.language_model import LanguageModelError

MAX_QUESTION_LENGTH = 500

logger = logging.getLogger(__name__)

QuestionText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUESTION_LENGTH)
]


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    question: QuestionText


class Source(BaseModel):
    title: str
    topic: str
    discovered_on: date
    links: list[str]


class AskResponse(BaseModel):
    answer: str
    sources: list[Source]
    """Empty when no saved discovery is about the question."""


def build_rag_api(answer_from_memory: AnswerFromMemory) -> FastAPI:
    api = FastAPI(title="Capivara IA — memória", version="0.1.0")

    @api.post("/ask")
    async def ask(request: AskRequest) -> AskResponse:
        # The pipeline is synchronous (httpx.Client, psycopg pool): a worker thread runs
        # it, so a slow model call never blocks the event loop for other requests.
        try:
            answer = await asyncio.to_thread(answer_from_memory.answer, request.question)
        except (DiscoveryMemoryError, LanguageModelError) as error:
            # %r: a line break inside the question cannot forge a new log line.
            logger.warning("Could not answer %r: %s", request.question, error)
            raise HTTPException(status_code=503, detail="memory or model unavailable") from error
        return _response(answer)

    @api.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    return api


def _response(answer: MemoryAnswer) -> AskResponse:
    if answer.source is None:
        return AskResponse(answer=answer.text, sources=[])
    source = answer.source
    return AskResponse(
        answer=answer.text,
        sources=[
            Source(
                title=source.title,
                topic=source.topic,
                discovered_on=source.discovered_on,
                links=list(source.sources),
            )
        ],
    )
