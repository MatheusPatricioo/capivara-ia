"""Publishing a video on a social network, whatever the network: Instagram today, TikTok
later. Each network is an adapter that implements SocialPublisher."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

MAX_POST_TEXT_LENGTH = 2200
"""Instagram's limit for a caption, hashtags included; TikTok allows more."""


class PublishingError(Exception):
    """Raised when a post cannot be published. The message, in Portuguese, is shown to her
    creator as is, so it never carries a token."""


@dataclass(frozen=True)
class PostToPublish:
    video_path: Path
    text: str
    """The caption and the hashtags, exactly as her creator approved them."""
    is_ai_generated: bool
    """Asks the network to label the post as made with AI, when it offers that."""


@dataclass(frozen=True)
class PublishedPost:
    url: str


class SocialPublisher(Protocol):
    @property
    def network_name(self) -> str: ...

    def publish(self, post: PostToPublish) -> PublishedPost:
        """Raises PublishingError when the network refuses or cannot be reached."""
        ...
