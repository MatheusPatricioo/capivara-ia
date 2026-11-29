"""Turning the accepted narration into captions her creator can review."""

from pathlib import Path
from typing import Protocol

from studio.captions import CaptionBlock, Word, format_srt, group_into_blocks, save_words

WORDS_FILE_NAME = "palavras.json"
CAPTIONS_FILE_NAME = "legenda.srt"


class WordTranscriber(Protocol):
    def transcribe(self, audio_path: Path) -> list[Word]: ...


class CaptioningError(Exception):
    pass


def words_path(folder: Path) -> Path:
    return folder / WORDS_FILE_NAME


def captions_path(folder: Path) -> Path:
    return folder / CAPTIONS_FILE_NAME


def write_captions(
    folder: Path, narration_path: Path, transcriber: WordTranscriber, overwrite: bool = False
) -> list[CaptionBlock]:
    """Transcribes the narration into palavras.json and legenda.srt."""
    ensure_can_write(folder, narration_path, overwrite)
    words = transcriber.transcribe(narration_path)
    if not words:
        raise CaptioningError("Nenhuma palavra foi reconhecida na narração.")
    blocks = group_into_blocks(words)
    save_words(words, words_path(folder))
    captions_path(folder).write_text(format_srt(blocks), encoding="utf-8")
    return blocks


def ensure_can_write(folder: Path, narration_path: Path, overwrite: bool) -> None:
    """Checked before the slow Whisper load. An existing legenda.srt may hold her
    creator's corrections, so it is kept unless overwrite."""
    if not narration_path.is_file():
        raise CaptioningError(
            f"Narração não encontrada: {narration_path}. Grave e aceite uma com studio.narrate."
        )
    if captions_path(folder).exists() and not overwrite:
        raise CaptioningError(
            f"{captions_path(folder)} já existe e pode ter as suas correções. "
            "Use --refazer para gerar de novo."
        )
