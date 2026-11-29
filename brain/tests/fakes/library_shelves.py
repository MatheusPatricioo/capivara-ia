from datetime import date

from src.domain.discovery import Discovery, DiscoveryStorageError
from src.domain.discovery_memory import DiscoveryMemoryError, RememberedDiscovery
from src.domain.web_search import SearchResult, WebSearchError


def a_discovery(title: str, topic: str = "natureza") -> Discovery:
    return Discovery(
        title=title,
        topic=topic,
        summary=f"Resumo sobre {title}.",
        sources=("https://example.org/fonte",),
        discovered_on=date(2026, 11, 20),
    )


class InMemoryDiscoveryArchive:
    """Saved discoveries by file name, the oldest first, like the Markdown folder."""

    def __init__(self, discoveries: dict[str, Discovery] | None = None) -> None:
        self._discoveries = dict(discoveries or {})

    def saved_file_names(self) -> list[str]:
        return list(self._discoveries)

    def read(self, file_name: str) -> Discovery:
        if file_name not in self._discoveries:
            raise DiscoveryStorageError(f"no discovery called {file_name}")
        return self._discoveries[file_name]


class CannedWebSearcher:
    def __init__(self, results: list[SearchResult]) -> None:
        self._results = results
        self.asked_max_results: list[int] = []

    def search(self, query: str, max_results: int) -> list[SearchResult]:
        self.asked_max_results.append(max_results)
        return self._results[:max_results]


class BrokenWebSearcher:
    def search(self, query: str, max_results: int) -> list[SearchResult]:
        raise WebSearchError("rate limited")


class CannedMemory:
    def __init__(self, remembered: list[RememberedDiscovery]) -> None:
        self._remembered = remembered

    def remember(self, file_name: str, discovery: Discovery) -> None:
        pass

    def recall(self, text: str, limit: int) -> list[RememberedDiscovery]:
        return self._remembered[:limit]


class OfflineMemory:
    def remember(self, file_name: str, discovery: Discovery) -> None:
        pass

    def recall(self, text: str, limit: int) -> list[RememberedDiscovery]:
        raise DiscoveryMemoryError("database offline")
