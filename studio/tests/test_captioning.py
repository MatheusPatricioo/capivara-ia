from pathlib import Path

import pytest

from studio.captioning import CaptioningError, captions_path, words_path, write_captions
from studio.captions import Word, load_words, parse_srt


class FakeTranscriber:
    def __init__(self, words: list[Word]) -> None:
        self._words = words

    def transcribe(self, audio_path: Path) -> list[Word]:
        return self._words


@pytest.fixture
def narration(tmp_path: Path) -> Path:
    narration_path = tmp_path / "narracao.wav"
    narration_path.write_bytes(b"RIFF")
    return narration_path


@pytest.fixture
def transcriber() -> FakeTranscriber:
    return FakeTranscriber([Word("oi", 0.0, 0.3), Word("gente!", 0.4, 0.8)])


def test_saves_every_word_with_its_time(
    tmp_path: Path, narration: Path, transcriber: FakeTranscriber
) -> None:
    write_captions(tmp_path, narration, transcriber)

    assert load_words(words_path(tmp_path)) == [Word("oi", 0.0, 0.3), Word("gente!", 0.4, 0.8)]


def test_saves_the_blocks_as_an_editable_srt(
    tmp_path: Path, narration: Path, transcriber: FakeTranscriber
) -> None:
    write_captions(tmp_path, narration, transcriber)

    assert [block.text for block in parse_srt(captions_path(tmp_path).read_text())] == ["oi gente!"]


def test_needs_an_accepted_narration(tmp_path: Path, transcriber: FakeTranscriber) -> None:
    with pytest.raises(CaptioningError, match="Narração não encontrada"):
        write_captions(tmp_path, tmp_path / "narracao.wav", transcriber)


def test_keeps_captions_that_may_hold_corrections(
    tmp_path: Path, narration: Path, transcriber: FakeTranscriber
) -> None:
    captions_path(tmp_path).write_text("corrigida à mão", encoding="utf-8")

    with pytest.raises(CaptioningError, match="--refazer"):
        write_captions(tmp_path, narration, transcriber)


def test_overwrites_the_captions_when_asked(
    tmp_path: Path, narration: Path, transcriber: FakeTranscriber
) -> None:
    captions_path(tmp_path).write_text("corrigida à mão", encoding="utf-8")

    write_captions(tmp_path, narration, transcriber, overwrite=True)

    assert "oi gente!" in captions_path(tmp_path).read_text(encoding="utf-8")


def test_a_silent_narration_has_no_captions(tmp_path: Path, narration: Path) -> None:
    with pytest.raises(CaptioningError, match="Nenhuma palavra"):
        write_captions(tmp_path, narration, FakeTranscriber([]))
