from pathlib import Path

import pytest

from src.application.reels_post_publisher import ReelsPostPublisher
from src.domain.publishing import PostToPublish, PublishedPost, PublishingError

CLIP_NAME = "reels-2026-11-29-153012"
POST_URL = "https://www.instagram.com/reel/abc/"


class FakeNetwork:
    network_name = "Rede de teste"

    def __init__(self) -> None:
        self.posts: list[PostToPublish] = []

    def publish(self, post: PostToPublish) -> PublishedPost:
        self.posts.append(post)
        return PublishedPost(POST_URL)


@pytest.fixture
def clips_dir(tmp_path: Path) -> Path:
    clip_folder = tmp_path / CLIP_NAME
    clip_folder.mkdir()
    (clip_folder / "final.mp4").write_bytes(b"video")
    return tmp_path


@pytest.fixture
def network() -> FakeNetwork:
    return FakeNetwork()


@pytest.fixture
def publisher(clips_dir: Path, network: FakeNetwork) -> ReelsPostPublisher:
    return ReelsPostPublisher(clips_dir, network, mark_ai_generated=True)


def test_publishes_the_final_video_of_the_clip(
    publisher: ReelsPostPublisher, network: FakeNetwork, clips_dir: Path
) -> None:
    publisher.publish(CLIP_NAME, "Olha eu! #capivara")

    assert network.posts[0].video_path == clips_dir / CLIP_NAME / "final.mp4"


def test_publishes_the_approved_text(publisher: ReelsPostPublisher, network: FakeNetwork) -> None:
    publisher.publish(CLIP_NAME, "  Olha eu! #capivara  ")

    assert network.posts[0].text == "Olha eu! #capivara"


def test_asks_for_the_ai_label(publisher: ReelsPostPublisher, network: FakeNetwork) -> None:
    publisher.publish(CLIP_NAME, "Olha eu!")

    assert network.posts[0].is_ai_generated is True


def test_gives_the_link_of_the_post(publisher: ReelsPostPublisher) -> None:
    assert publisher.publish(CLIP_NAME, "Olha eu!").url == POST_URL


def test_a_clip_name_with_a_path_is_refused(
    publisher: ReelsPostPublisher, network: FakeNetwork
) -> None:
    with pytest.raises(PublishingError):
        publisher.publish("../segredos", "Olha eu!")


def test_a_clip_without_final_video_is_refused(publisher: ReelsPostPublisher) -> None:
    with pytest.raises(PublishingError):
        publisher.publish("reels-2026-01-01-000000", "Olha eu!")


def test_a_text_over_the_limit_is_refused(publisher: ReelsPostPublisher) -> None:
    with pytest.raises(PublishingError):
        publisher.publish(CLIP_NAME, "a" * 2201)


def test_nothing_reaches_the_network_when_refused(
    publisher: ReelsPostPublisher, network: FakeNetwork
) -> None:
    with pytest.raises(PublishingError):
        publisher.publish("../segredos", "Olha eu!")

    assert network.posts == []
