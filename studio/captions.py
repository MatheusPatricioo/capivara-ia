"""Captions: the spoken words with their times, grouped into short TikTok-style blocks.

palavras.json keeps every word as Whisper heard it; legenda.srt keeps the blocks, for
her creator to review and edit before the captions are burned into the video.
"""

import json
import re
from dataclasses import asdict, dataclass
from pathlib import Path

MIN_WORDS_PER_BLOCK = 2
MAX_WORDS_PER_BLOCK = 4
# A breath longer than this between two words starts a new block.
PAUSE_SECONDS = 0.35
SENTENCE_END = (".", "!", "?", "…")
CLAUSE_END = (",", ";", ":")
SRT_TIME = re.compile(r"(\d+):(\d{2}):(\d{2})[,.](\d{3})")
SRT_TIMING_LINE = re.compile(rf"{SRT_TIME.pattern}\s*-->\s*{SRT_TIME.pattern}")
MILLISECONDS_PER_SECOND = 1000
SECONDS_PER_MINUTE = 60
MINUTES_PER_HOUR = 60


@dataclass(frozen=True)
class Word:
    text: str
    start: float
    end: float


@dataclass(frozen=True)
class CaptionBlock:
    start: float
    end: float
    text: str


def group_into_blocks(words: list[Word]) -> list[CaptionBlock]:
    """Blocks of 2 to 4 words. A block closes early at the end of a clause (once it has
    2 words), at the end of a sentence or before a long pause, so it never mixes two ideas.
    A word left alone in the same breath as the block before it is not shown by itself:
    it joins that block when there is room, or takes its last word along."""
    groups: list[list[Word]] = []
    current: list[Word] = []
    for index, word in enumerate(words):
        current.append(word)
        next_word = words[index + 1] if index + 1 < len(words) else None
        if _closes_block(current, next_word):
            groups.append(current)
            current = []
    if current:
        groups.append(current)
    return [_block_of(group) for group in _without_lone_words(groups)]


def _closes_block(current: list[Word], next_word: Word | None) -> bool:
    last = current[-1]
    if len(current) >= MAX_WORDS_PER_BLOCK or last.text.endswith(SENTENCE_END):
        return True
    if next_word is not None and next_word.start - last.end > PAUSE_SECONDS:
        return True
    return len(current) >= MIN_WORDS_PER_BLOCK and last.text.endswith(CLAUSE_END)


def _without_lone_words(groups: list[list[Word]]) -> list[list[Word]]:
    result: list[list[Word]] = []
    for group in groups:
        previous = result[-1] if result else None
        if previous is None or len(group) > 1 or not _same_breath(previous, group[0]):
            result.append(group)
        elif len(previous) < MAX_WORDS_PER_BLOCK:
            previous.append(group[0])
        else:
            result.append([previous.pop(), group[0]])
    return result


def _same_breath(previous: list[Word], lone_word: Word) -> bool:
    """The lone word continues the previous block's idea: no punctuation and no long pause
    between them. "Ela dormiu." followed by "Fim." stays apart."""
    last = previous[-1]
    if last.text.endswith(SENTENCE_END + CLAUSE_END):
        return False
    return lone_word.start - last.end <= PAUSE_SECONDS


def _block_of(group: list[Word]) -> CaptionBlock:
    return CaptionBlock(group[0].start, group[-1].end, " ".join(word.text for word in group))


def format_srt(blocks: list[CaptionBlock]) -> str:
    entries = [
        f"{number}\n{_srt_time(block.start)} --> {_srt_time(block.end)}\n{block.text}\n"
        for number, block in enumerate(blocks, start=1)
    ]
    return "\n".join(entries)


def parse_srt(text: str) -> list[CaptionBlock]:
    """Tolerant of hand edits: blank lines between blocks, a dot instead of a comma in the
    times, text over several lines (joined with a space) and missing numbers."""
    blocks: list[CaptionBlock] = []
    for entry in re.split(r"\n\s*\n", text.replace("\r\n", "\n").strip()):
        lines = [line.strip() for line in entry.split("\n") if line.strip()]
        timing_index = next(
            (index for index, line in enumerate(lines) if SRT_TIMING_LINE.search(line)), None
        )
        if timing_index is None:
            continue
        timing = SRT_TIMING_LINE.search(lines[timing_index])
        assert timing is not None
        groups = timing.groups()
        caption_text = " ".join(lines[timing_index + 1 :])
        if caption_text:
            blocks.append(
                CaptionBlock(_seconds_of(groups[:4]), _seconds_of(groups[4:]), caption_text)
            )
    return blocks


def save_words(words: list[Word], path: Path) -> None:
    path.write_text(
        json.dumps([asdict(word) for word in words], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )


def load_words(path: Path) -> list[Word]:
    return [Word(**entry) for entry in json.loads(path.read_text(encoding="utf-8"))]


def _srt_time(seconds: float) -> str:
    total_milliseconds = round(seconds * MILLISECONDS_PER_SECOND)
    whole_seconds, milliseconds = divmod(total_milliseconds, MILLISECONDS_PER_SECOND)
    whole_minutes, second = divmod(whole_seconds, SECONDS_PER_MINUTE)
    hour, minute = divmod(whole_minutes, MINUTES_PER_HOUR)
    return f"{hour:02d}:{minute:02d}:{second:02d},{milliseconds:03d}"


def _seconds_of(time_parts: tuple[str | None, ...]) -> float:
    hour, minute, second, milliseconds = (int(part or 0) for part in time_parts)
    whole_seconds = (hour * MINUTES_PER_HOUR + minute) * SECONDS_PER_MINUTE + second
    return whole_seconds + milliseconds / MILLISECONDS_PER_SECOND
