"""HTTP API over the RAG: questions answered from her discoveries, with the sources.
Run from brain/: python -m src.capybara_api (see docs/api.md)."""

import httpx
import uvicorn

from src.application.answer_from_memory import AnswerFromMemory
from src.infrastructure.logging_setup import configure_console_logging
from src.infrastructure.ollama_language_model import OllamaLanguageModel
from src.infrastructure.prompt_loader import load_prompt
from src.infrastructure.rag_api import build_rag_api
from src.infrastructure.settings import Settings
from src.live_capybara import build_related_discoveries
from src.long_term_memory import open_long_term_memory

ANSWER_FROM_MEMORY_NAME = "answer_from_memory"


def main() -> None:
    settings = Settings()
    # A server logs to the terminal, next to uvicorn's own lines (docker logs in a container).
    configure_console_logging(settings.log_level)
    with (
        httpx.Client(
            base_url=settings.ollama_base_url, timeout=settings.ollama_timeout_seconds
        ) as http_client,
        open_long_term_memory(settings, http_client) as memory,
    ):
        language_model = OllamaLanguageModel(
            client=http_client,
            model=settings.ollama_model,
            generation_options=settings.ollama_generation_options(),
            keep_alive=settings.ollama_keep_alive,
        )
        answer_from_memory = AnswerFromMemory(
            build_related_discoveries(settings, memory, language_model),
            language_model,
            load_prompt(ANSWER_FROM_MEMORY_NAME),
        )
        uvicorn.run(
            build_rag_api(answer_from_memory), host=settings.api_host, port=settings.api_port
        )


if __name__ == "__main__":
    main()
