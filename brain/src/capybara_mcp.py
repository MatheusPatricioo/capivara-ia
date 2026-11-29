"""MCP server: the capybara's discoveries, memory, diary, letters and web search for any
MCP client, over stdio. Run from brain/: python -m src.capybara_mcp (see docs/mcp.md).

On stdio, stdout carries the protocol: the brain logs only to its log file, never print.
"""

import httpx

from src.application.capybara_library import CapybaraLibrary, LibraryShelves
from src.capybara_tools import build_web_searcher
from src.infrastructure.logging_setup import configure_logging
from src.infrastructure.markdown_diary import MarkdownDiary
from src.infrastructure.markdown_discovery_repository import MarkdownDiscoveryRepository
from src.infrastructure.markdown_mailbox import MarkdownMailbox
from src.infrastructure.mcp_server import build_mcp_server
from src.infrastructure.settings import Settings
from src.long_term_memory import open_long_term_memory


def main() -> None:
    settings = Settings()
    configure_logging(settings.log_file, settings.log_level)
    with (
        httpx.Client(
            base_url=settings.ollama_base_url, timeout=settings.ollama_timeout_seconds
        ) as http_client,
        open_long_term_memory(settings, http_client) as memory,
    ):
        shelves = LibraryShelves(
            archive=MarkdownDiscoveryRepository(settings.discoveries_dir),
            diary=MarkdownDiary(settings.discoveries_dir),
            mailbox=MarkdownMailbox(settings.discoveries_dir),
            web_searcher=build_web_searcher(settings, http_client),
            memory=memory,
        )
        build_mcp_server(CapybaraLibrary(shelves)).run("stdio")


if __name__ == "__main__":
    main()
