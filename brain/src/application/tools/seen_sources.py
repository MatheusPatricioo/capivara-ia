from collections.abc import Iterable
from urllib.parse import unquote

from src.domain.web_search import SearchResult


class SeenSources:
    """Remembers the URLs that web_search showed to the model in the current conversation,
    and what she read of each one (the evidence her source reviewer checks)."""

    def __init__(self) -> None:
        self._comparable_urls: set[str] = set()
        self._latest_results: tuple[str, ...] = ()
        self._pages: dict[str, SearchResult] = {}

    def remember_pages(self, pages: Iterable[SearchResult]) -> None:
        """Each page as she saw it: title, URL and the snippet the way it was shown."""
        page_list = list(pages)
        for page in page_list:
            self._pages[_comparable(page.url)] = page
        self.remember(page.url for page in page_list)

    def evidence_for(self, urls: Iterable[str]) -> str:
        """What she read of these sources, one block per page she really saw."""
        blocks = []
        for url in urls:
            page = self._pages.get(_comparable(url))
            if page is not None:
                blocks.append(f"{page.title}\n{page.url}\n{page.snippet}")
        return "\n\n".join(blocks)

    def remember(self, urls: Iterable[str]) -> None:
        cleaned_urls = tuple(url.strip() for url in urls)
        self._comparable_urls.update(_comparable(url) for url in cleaned_urls)
        if cleaned_urls:
            self._latest_results = cleaned_urls

    def contains(self, url: str) -> bool:
        """The same link written encoded ("Sat%C3%A9lites") or not ("Satélites") matches."""
        return _comparable(url) in self._comparable_urls

    @property
    def latest_results(self) -> tuple[str, ...]:
        """The URLs of the most recent search that found something, as it returned them."""
        return self._latest_results

    @property
    def is_empty(self) -> bool:
        return not self._comparable_urls


def _comparable(url: str) -> str:
    return unquote(url.strip())
