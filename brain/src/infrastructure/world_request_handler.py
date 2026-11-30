"""Answers what a visual client asks about the capybara's saved things, and her post
suggestions for the Reels videos.

It turns each request into exactly one reply: the expected one, or a RequestFailedReply,
so the client never waits for an answer that will not come.
"""

import base64
import logging
from typing import Protocol, assert_never

from src.domain.language_model import LanguageModelError
from src.domain.post import PostSuggestion
from src.domain.publishing import PublishedPost, PublishingError
from src.domain.search_log import SearchLogError, SearchRecord
from src.infrastructure.jsonl_search_log import JsonlSearchLog
from src.infrastructure.saved_files_reader import (
    SavedFile,
    SavedFileNotFoundError,
    SavedFilesReader,
    SavedFileUnreadableError,
)
from src.infrastructure.world_messages import WORLD_DATE_FORMAT
from src.infrastructure.world_requests import (
    DiscoveryListReply,
    DiscoveryReply,
    DrawingListReply,
    DrawingReply,
    FoundPage,
    GetDiscoveryRequest,
    GetDrawingRequest,
    GetSearchHistoryRequest,
    ListDiscoveriesRequest,
    ListDrawingsRequest,
    PostPublishedReply,
    PostSuggestionReply,
    PublishFailedReply,
    PublishPostRequest,
    RequestFailedReply,
    SavedItemSummary,
    SearchEntry,
    SearchHistoryReply,
    SuggestPostRequest,
    WorldReply,
    WorldRequest,
)

logger = logging.getLogger(__name__)


class PostSuggester(Protocol):
    def suggest(self, narration: str) -> PostSuggestion: ...


class PostPublisher(Protocol):
    def publish(self, clip_name: str, text: str) -> PublishedPost: ...


NOT_CONFIGURED_MESSAGE = (
    "O Instagram não está configurado: defina INSTAGRAM_USER_ID e INSTAGRAM_ACCESS_TOKEN "
    "no brain/.env e reinicie o cérebro."
)


class WorldRequestHandler:
    def __init__(self, saved_files: SavedFilesReader, search_log: JsonlSearchLog) -> None:
        self._saved_files = saved_files
        self._search_log = search_log
        self._post_suggester: PostSuggester | None = None
        self._post_publisher: PostPublisher | None = None
        self._network_name = ""

    def suggest_posts_with(self, post_suggester: PostSuggester) -> None:
        """Her model is made after the world server opens: until it is given here, post
        suggestions fail as unavailable."""
        self._post_suggester = post_suggester

    def publish_posts_with(self, post_publisher: PostPublisher, network_name: str) -> None:
        """Without it, publishing fails with a message on how to configure the network."""
        self._post_publisher = post_publisher
        self._network_name = network_name

    def handle(self, request: WorldRequest) -> WorldReply:
        try:
            return self._answer(request)
        except SavedFileNotFoundError:
            return RequestFailedReply(request_id=request.request_id, reason="not_found")
        except LanguageModelError:
            logger.warning("Could not suggest a post", exc_info=True)
            return RequestFailedReply(request_id=request.request_id, reason="unavailable")
        except (SavedFileUnreadableError, SearchLogError):
            logger.exception("Could not answer the request %s", request.type)
            return RequestFailedReply(request_id=request.request_id, reason="unreadable")

    def _answer(self, request: WorldRequest) -> WorldReply:
        match request:
            case ListDiscoveriesRequest():
                return DiscoveryListReply(
                    request_id=request.request_id,
                    folder=request.folder,
                    folder_path=self._saved_files.folder_path(request.folder).as_posix(),
                    discoveries=_summaries(self._saved_files.notes(request.folder)),
                )
            case GetDiscoveryRequest():
                return self._discovery(request)
            case ListDrawingsRequest():
                return DrawingListReply(
                    request_id=request.request_id,
                    folder_path=self._saved_files.folder_path("discoveries").as_posix(),
                    drawings=_summaries(self._saved_files.drawings()),
                )
            case GetDrawingRequest():
                return self._drawing(request)
            case GetSearchHistoryRequest():
                return SearchHistoryReply(
                    request_id=request.request_id,
                    searches=[_search_entry(record) for record in self._search_log.newest_first()],
                )
            case SuggestPostRequest():
                return self._post_suggestion(request)
            case PublishPostRequest():
                return self._publication(request)
            case _:
                assert_never(request)

    def _publication(self, request: PublishPostRequest) -> PostPublishedReply | PublishFailedReply:
        if self._post_publisher is None:
            return PublishFailedReply(request_id=request.request_id, message=NOT_CONFIGURED_MESSAGE)
        try:
            published = self._post_publisher.publish(request.clip, request.text)
        except PublishingError as error:
            logger.warning("Could not publish %s: %s", request.clip, error)
            return PublishFailedReply(request_id=request.request_id, message=str(error))
        return PostPublishedReply(
            request_id=request.request_id, network=self._network_name, url=published.url
        )

    def _post_suggestion(self, request: SuggestPostRequest) -> PostSuggestionReply:
        if self._post_suggester is None:
            raise LanguageModelError("Her model is not ready yet")
        suggestion = self._post_suggester.suggest(request.narration)
        return PostSuggestionReply(
            request_id=request.request_id,
            caption=suggestion.caption,
            hashtags=list(suggestion.hashtags),
        )

    def _discovery(self, request: GetDiscoveryRequest) -> DiscoveryReply:
        markdown = self._saved_files.note_text(request.folder, request.id)
        return DiscoveryReply(
            request_id=request.request_id,
            folder=request.folder,
            id=request.id,
            # The same title the list showed, so a note never changes name when opened.
            title=self._saved_files.note(request.folder, request.id).title,
            markdown=markdown,
        )

    def _drawing(self, request: GetDrawingRequest) -> DrawingReply:
        png = self._saved_files.drawing_png(request.id)
        return DrawingReply(
            request_id=request.request_id,
            id=request.id,
            title=self._saved_files.drawing(request.id).title,
            png_base64=base64.b64encode(png).decode("ascii"),
        )


def _summaries(saved_files: list[SavedFile]) -> list[SavedItemSummary]:
    return [
        SavedItemSummary(
            id=saved_file.file_name,
            title=saved_file.title,
            saved_at=saved_file.saved_at.strftime(WORLD_DATE_FORMAT),
            done=saved_file.done,
        )
        for saved_file in saved_files
    ]


def _search_entry(record: SearchRecord) -> SearchEntry:
    return SearchEntry(
        searched_at=record.searched_at.strftime(WORLD_DATE_FORMAT),
        query=record.query,
        pages=[FoundPage(title=page.title, url=page.url) for page in record.results],
    )
