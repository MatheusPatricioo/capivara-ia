"""A post for a social network: the caption under the video and its hashtags."""

import re
from dataclasses import dataclass

MAX_HASHTAGS = 8
MAX_CAPTION_LENGTH = 2200
"""Instagram's limit for a caption, hashtags included."""
_NOT_ALLOWED_IN_HASHTAG = re.compile(r"[^\w]", re.UNICODE)
_HASHTAG_IN_TEXT = re.compile(r"#\w+", re.UNICODE)


class InvalidPostError(Exception):
    """Raised when a suggested post has no caption to show."""


@dataclass(frozen=True)
class PostSuggestion:
    """A caption and hashtags her creator reviews and edits before anything is posted."""

    caption: str
    hashtags: tuple[str, ...]

    @classmethod
    def create(cls, caption: str, hashtags: list[str]) -> "PostSuggestion":
        """Cleans what the model wrote: hashtags become "#word" (no spaces, no repeats, at
        most MAX_HASHTAGS), and hashtags written inside the caption move to the hashtags,
        so each field holds only its own part. Raises InvalidPostError when the caption is
        empty."""
        hashtags_in_caption = _HASHTAG_IN_TEXT.findall(caption)
        clean_caption = re.sub(r" {2,}", " ", _HASHTAG_IN_TEXT.sub("", caption)).strip()
        if not clean_caption:
            raise InvalidPostError("The suggested caption is empty")
        clean_hashtags = _clean_hashtags([*hashtags, *hashtags_in_caption])
        room_for_caption = MAX_CAPTION_LENGTH - len(" ".join(clean_hashtags)) - 2
        return cls(clean_caption[:room_for_caption].rstrip(), clean_hashtags)


def _clean_hashtags(hashtags: list[str]) -> tuple[str, ...]:
    cleaned: list[str] = []
    for hashtag in hashtags:
        word = _NOT_ALLOWED_IN_HASHTAG.sub("", hashtag)
        tag = f"#{word.lower()}"
        if word and tag not in cleaned:
            cleaned.append(tag)
    return tuple(cleaned[:MAX_HASHTAGS])
