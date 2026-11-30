from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import parse_qs

import httpx
import pytest
from pydantic import SecretStr

from src.domain.publishing import PostToPublish, PublishingError
from src.infrastructure.instagram_reels_publisher import InstagramReelsPublisher

USER_ID = "1784"
TOKEN = "segredo-do-token"
UPLOAD_URI = "https://rupload.facebook.com/ig-api-upload/v27.0/555"
PERMALINK = "https://www.instagram.com/reel/abc/"
VIDEO = b"bytes of the captioned video"


@dataclass
class FakeGraph:
    """Answers like the Graph API and rupload, and remembers every request."""

    statuses: list[str] = field(default_factory=lambda: ["IN_PROGRESS", "FINISHED"])
    container_answer: dict[str, object] = field(
        default_factory=lambda: {"id": "555", "uri": UPLOAD_URI}
    )
    requests: list[httpx.Request] = field(default_factory=list)
    failed_uploads_left: int = 0

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.requests.append(request)
        path = request.url.path
        if request.url.host == "rupload.facebook.com":
            if self.failed_uploads_left > 0:
                self.failed_uploads_left -= 1
                return httpx.Response(
                    500, json={"debug_info": {"message": "Request processing failed"}}
                )
            return httpx.Response(200, json={"success": True, "message": "Upload successful."})
        if path.endswith(f"/{USER_ID}/media"):
            return httpx.Response(200, json=self.container_answer)
        if path.endswith("/media_publish"):
            return httpx.Response(200, json={"id": "999"})
        if path.endswith("/555"):
            return httpx.Response(200, json={"status_code": self.statuses.pop(0)})
        if path.endswith("/999"):
            return httpx.Response(200, json={"permalink": PERMALINK, "id": "999"})
        return httpx.Response(404, json={"error": {"message": "unknown path"}})

    def form_of(self, path_end: str) -> dict[str, list[str]]:
        request = next(item for item in self.requests if item.url.path.endswith(path_end))
        return parse_qs(request.content.decode())

    def upload(self) -> httpx.Request:
        return next(item for item in self.requests if item.url.host == "rupload.facebook.com")


@pytest.fixture
def graph() -> FakeGraph:
    return FakeGraph()


@pytest.fixture
def publisher(graph: FakeGraph) -> InstagramReelsPublisher:
    return InstagramReelsPublisher(
        USER_ID,
        SecretStr(TOKEN),
        "v27.0",
        transport=httpx.MockTransport(graph.handle),
        sleep=lambda seconds: None,
    )


@pytest.fixture
def post(tmp_path: Path) -> PostToPublish:
    video_path = tmp_path / "final.mp4"
    video_path.write_bytes(VIDEO)
    return PostToPublish(video_path, "Olha eu! #capivara", is_ai_generated=True)


def test_gives_the_permalink_of_the_published_reel(
    publisher: InstagramReelsPublisher, post: PostToPublish
) -> None:
    assert publisher.publish(post).url == PERMALINK


def test_creates_a_reels_container_for_a_resumable_upload(
    publisher: InstagramReelsPublisher, post: PostToPublish, graph: FakeGraph
) -> None:
    publisher.publish(post)

    form = graph.form_of(f"/{USER_ID}/media")
    assert (form["media_type"], form["upload_type"]) == (["REELS"], ["resumable"])


def test_the_container_carries_the_approved_text(
    publisher: InstagramReelsPublisher, post: PostToPublish, graph: FakeGraph
) -> None:
    publisher.publish(post)

    assert graph.form_of(f"/{USER_ID}/media")["caption"] == ["Olha eu! #capivara"]


def test_the_container_asks_for_the_ai_label(
    publisher: InstagramReelsPublisher, post: PostToPublish, graph: FakeGraph
) -> None:
    publisher.publish(post)

    assert graph.form_of(f"/{USER_ID}/media")["is_ai_generated"] == ["true"]


def test_without_the_ai_label_the_container_does_not_ask_for_it(
    publisher: InstagramReelsPublisher, post: PostToPublish, graph: FakeGraph
) -> None:
    publisher.publish(PostToPublish(post.video_path, post.text, is_ai_generated=False))

    assert "is_ai_generated" not in graph.form_of(f"/{USER_ID}/media")


def test_uploads_the_local_file_to_the_uri_instagram_gave(
    publisher: InstagramReelsPublisher, post: PostToPublish, graph: FakeGraph
) -> None:
    publisher.publish(post)

    upload = graph.upload()
    assert (str(upload.url), upload.content) == (UPLOAD_URI, VIDEO)


def test_the_upload_says_where_it_starts_and_how_big_it_is(
    publisher: InstagramReelsPublisher, post: PostToPublish, graph: FakeGraph
) -> None:
    publisher.publish(post)

    upload = graph.upload()
    assert (upload.headers["offset"], upload.headers["file_size"]) == ("0", str(len(VIDEO)))


def test_publishes_the_container_once_it_is_processed(
    publisher: InstagramReelsPublisher, post: PostToPublish, graph: FakeGraph
) -> None:
    publisher.publish(post)

    assert graph.form_of("/media_publish")["creation_id"] == ["555"]


def test_the_token_never_goes_in_a_url(
    publisher: InstagramReelsPublisher, post: PostToPublish, graph: FakeGraph
) -> None:
    publisher.publish(post)

    assert all(TOKEN not in str(request.url) for request in graph.requests)


def test_a_video_instagram_rejects_is_not_published(
    publisher: InstagramReelsPublisher, post: PostToPublish, graph: FakeGraph
) -> None:
    graph.statuses = ["ERROR"]

    with pytest.raises(PublishingError):
        publisher.publish(post)


def test_a_video_that_never_finishes_processing_fails(
    publisher: InstagramReelsPublisher, post: PostToPublish, graph: FakeGraph
) -> None:
    graph.statuses = ["IN_PROGRESS"] * 30

    with pytest.raises(PublishingError):
        publisher.publish(post)


def test_a_refused_container_shows_instagrams_message(
    publisher: InstagramReelsPublisher, post: PostToPublish, graph: FakeGraph
) -> None:
    graph.container_answer = {"error": {"message": "Invalid OAuth access token."}}

    with pytest.raises(PublishingError, match="Invalid OAuth access token"):
        publisher.publish(post)


def test_an_unreachable_instagram_fails_without_the_token(post: PostToPublish) -> None:
    def refuse(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("no network", request=request)

    publisher = InstagramReelsPublisher(
        USER_ID, SecretStr(TOKEN), "v27.0", transport=httpx.MockTransport(refuse)
    )

    with pytest.raises(PublishingError) as failure:
        publisher.publish(post)
    assert TOKEN not in str(failure.value)


def test_an_upload_that_fails_for_a_moment_is_sent_again(
    graph: FakeGraph, publisher: InstagramReelsPublisher, post: PostToPublish
) -> None:
    graph.failed_uploads_left = 2

    assert publisher.publish(post).url == PERMALINK


def test_an_upload_that_keeps_failing_is_not_published(
    graph: FakeGraph, publisher: InstagramReelsPublisher, post: PostToPublish
) -> None:
    graph.failed_uploads_left = 3

    with pytest.raises(PublishingError, match="falhou 3 vezes: Request processing failed"):
        publisher.publish(post)
    assert not any(request.url.path.endswith("/media_publish") for request in graph.requests)
