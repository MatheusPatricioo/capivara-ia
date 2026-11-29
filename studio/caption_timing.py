"""The time of each word of a caption block, for the highlight that follows the voice."""

import string

from studio.captions import CaptionBlock, Word

PUNCTUATION = string.punctuation + "…“”«»"


def timed_words(block: CaptionBlock, heard_words: list[Word]) -> list[Word]:
    """The block's words with their times.

    When the block still has the words Whisper heard (only the spelling or punctuation was
    corrected), each one keeps its exact time. When her creator changed the words, the
    block's time is shared among them by length, since there is no better clue.
    """
    block_words = block.text.split()
    heard = [word for word in heard_words if block.start <= _middle(word) <= block.end]
    if [_normalized(word.text) for word in heard] == [_normalized(text) for text in block_words]:
        return [
            Word(text, word.start, word.end) for text, word in zip(block_words, heard, strict=True)
        ]
    return _shared_by_length(block, block_words)


def _shared_by_length(block: CaptionBlock, block_words: list[str]) -> list[Word]:
    total_length = sum(len(text) for text in block_words)
    duration = block.end - block.start
    words = []
    start = block.start
    for text in block_words:
        end = start + duration * len(text) / total_length
        words.append(Word(text, round(start, 3), round(end, 3)))
        start = end
    return words


def _middle(word: Word) -> float:
    return (word.start + word.end) / 2


def _normalized(text: str) -> str:
    return text.strip(PUNCTUATION).lower()
