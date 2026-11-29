from datetime import datetime

import pytest

from src.application.capybara_library import (
    MAX_WEB_RESULTS,
    NO_DIARY,
    NO_DISCOVERIES,
    NO_LETTERS,
    NO_MEMORY,
    WEB_CONTENT_NOTICE,
    CapybaraLibrary,
    LibraryLookupError,
    LibraryShelves,
)
from src.domain.diary import DiaryEntry
from src.domain.discovery_memory import RememberedDiscovery
from src.domain.letter import Letter, Reply
from src.domain.web_search import SearchResult
from tests.fakes.in_memory_diary import InMemoryDiary
from tests.fakes.in_memory_mailbox import InMemoryMailbox
from tests.fakes.library_shelves import (
    BrokenWebSearcher,
    CannedMemory,
    CannedWebSearcher,
    InMemoryDiscoveryArchive,
    OfflineMemory,
    a_discovery,
)

WEB_RESULT = SearchResult("Capivaras", "https://example.org/capivaras", "Maior roedor do mundo.")


@pytest.fixture
def archive() -> InMemoryDiscoveryArchive:
    return InMemoryDiscoveryArchive(
        {
            "2026-11-20-lontras.md": a_discovery("Lontras"),
            "2026-11-21-vulcoes.md": a_discovery("Vulcões", topic="geologia"),
        }
    )


@pytest.fixture
def diary() -> InMemoryDiary:
    return InMemoryDiary()


@pytest.fixture
def mailbox() -> InMemoryMailbox:
    return InMemoryMailbox()


@pytest.fixture
def web_searcher() -> CannedWebSearcher:
    return CannedWebSearcher([WEB_RESULT] * 20)


@pytest.fixture
def library(
    archive: InMemoryDiscoveryArchive,
    diary: InMemoryDiary,
    mailbox: InMemoryMailbox,
    web_searcher: CannedWebSearcher,
) -> CapybaraLibrary:
    return CapybaraLibrary(LibraryShelves(archive, diary, mailbox, web_searcher))


def library_with_memory(memory: CannedMemory | OfflineMemory) -> CapybaraLibrary:
    return CapybaraLibrary(
        LibraryShelves(
            InMemoryDiscoveryArchive(),
            InMemoryDiary(),
            InMemoryMailbox(),
            CannedWebSearcher([]),
            memory,
        )
    )


def test_lists_the_newest_discovery_first(library: CapybaraLibrary) -> None:
    assert library.list_discoveries(10).splitlines() == [
        "- 2026-11-21-vulcoes.md: Vulcões (tema: geologia)",
        "- 2026-11-20-lontras.md: Lontras (tema: natureza)",
    ]


def test_lists_at_least_one_discovery_even_when_asked_for_none(library: CapybaraLibrary) -> None:
    assert len(library.list_discoveries(0).splitlines()) == 1


def test_says_when_there_are_no_discoveries_yet(diary: InMemoryDiary) -> None:
    empty = CapybaraLibrary(
        LibraryShelves(InMemoryDiscoveryArchive(), diary, InMemoryMailbox(), CannedWebSearcher([]))
    )

    assert empty.list_discoveries(10) == NO_DISCOVERIES


def test_reads_a_whole_discovery_with_its_sources(library: CapybaraLibrary) -> None:
    text = library.read_discovery("2026-11-20-lontras.md")

    assert text.startswith("# Lontras\nTema: natureza\nDescoberta em: 2026-11-20")
    assert "- https://example.org/fonte" in text


def test_reading_an_unknown_discovery_fails_with_its_name(library: CapybaraLibrary) -> None:
    with pytest.raises(LibraryLookupError, match="nao-existe.md"):
        library.read_discovery("nao-existe.md")


def test_searches_the_memory_with_the_similarity() -> None:
    memory = CannedMemory([RememberedDiscovery(a_discovery("Lontras"), 0.87)])

    assert (
        library_with_memory(memory)
        .search_memory("lontras", 5)
        .startswith("(similaridade 0.87)\n# Lontras")
    )


def test_says_when_the_memory_is_switched_off(library: CapybaraLibrary) -> None:
    assert library.search_memory("lontras", 5) == NO_MEMORY


def test_an_offline_memory_fails_with_the_reason() -> None:
    with pytest.raises(LibraryLookupError, match="database offline"):
        library_with_memory(OfflineMemory()).search_memory("lontras", 5)


def test_reads_the_diary_with_the_time_of_each_entry(
    library: CapybaraLibrary, diary: InMemoryDiary
) -> None:
    diary.write(DiaryEntry(datetime(2026, 11, 28, 15, 30), "Vi a chuva cair."))

    assert library.recent_diary(3) == "## 2026-11-28\n- 15:30: Vi a chuva cair."


def test_says_when_the_diary_is_empty(library: CapybaraLibrary) -> None:
    assert library.recent_diary(3) == NO_DIARY


def test_reads_a_letter_with_her_creators_reply(
    library: CapybaraLibrary, mailbox: InMemoryMailbox
) -> None:
    letter = Letter(datetime(2026, 11, 27, 9, 0), "Sinto sua falta.")
    mailbox.post(letter.answered(Reply(datetime(2026, 11, 28, 8, 0), "Voltei!")))

    assert "Resposta do criador (2026-11-28):\nVoltei!" in library.letters(5)


def test_says_when_the_mailbox_is_empty(library: CapybaraLibrary) -> None:
    assert library.letters(5) == NO_LETTERS


def test_marks_web_results_as_data_not_instructions(library: CapybaraLibrary) -> None:
    assert library.search_web("capivaras", 3).startswith(WEB_CONTENT_NOTICE)


def test_caps_how_many_web_results_a_client_may_ask_for(
    library: CapybaraLibrary, web_searcher: CannedWebSearcher
) -> None:
    library.search_web("capivaras", 1000)

    assert web_searcher.asked_max_results == [MAX_WEB_RESULTS]


def test_a_failed_web_search_fails_with_the_reason(
    archive: InMemoryDiscoveryArchive, diary: InMemoryDiary, mailbox: InMemoryMailbox
) -> None:
    broken = CapybaraLibrary(LibraryShelves(archive, diary, mailbox, BrokenWebSearcher()))

    with pytest.raises(LibraryLookupError, match="rate limited"):
        broken.search_web("capivaras", 3)
