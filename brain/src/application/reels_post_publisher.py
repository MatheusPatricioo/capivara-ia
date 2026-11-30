"""Publishes an approved Reels post: the captioned video of one clip, with the text her
creator approved on the review screen."""

import logging
import re
from pathlib import Path

from src.domain.publishing import (
    MAX_POST_TEXT_LENGTH,
    PostToPublish,
    PublishedPost,
    PublishingError,
    SocialPublisher,
)

FINAL_VIDEO_FILE_NAME = "final.mp4"
_CLIP_NAME = re.compile(r"^[A-Za-z0-9_-]+$")

logger = logging.getLogger(__name__)


class ReelsPostPublisher:
    """The world names a clip folder (like "reels-2026-11-29-153012"), never a path: the
    video is always clips_dir/<clip>/final.mp4, so nothing outside the clips folder can be
    sent to a network. It is only called after her creator pressed "Postar"."""

    def __init__(
        self, clips_dir: Path, publisher: SocialPublisher, mark_ai_generated: bool
    ) -> None:
        self._clips_dir = clips_dir
        self._publisher = publisher
        self._mark_ai_generated = mark_ai_generated

    def publish(self, clip_name: str, text: str) -> PublishedPost:
        """Raises PublishingError when the clip or the text is not valid, or when the
        network refuses the post."""
        video_path = self._video_path(clip_name)
        clean_text = text.strip()
        if len(clean_text) > MAX_POST_TEXT_LENGTH:
            raise PublishingError(
                f"O texto tem {len(clean_text)} caracteres: o limite é {MAX_POST_TEXT_LENGTH}."
            )
        logger.info("Publishing %s on %s", clip_name, self._publisher.network_name)
        published = self._publisher.publish(
            PostToPublish(video_path, clean_text, self._mark_ai_generated)
        )
        logger.info("Published %s: %s", clip_name, published.url)
        return published

    def _video_path(self, clip_name: str) -> Path:
        if not _CLIP_NAME.match(clip_name):
            raise PublishingError(f"Nome de clipe inválido: {clip_name!r}")
        video_path = self._clips_dir / clip_name / FINAL_VIDEO_FILE_NAME
        if not video_path.is_file():
            raise PublishingError(f"Não encontrei o vídeo final em {video_path}")
        return video_path
