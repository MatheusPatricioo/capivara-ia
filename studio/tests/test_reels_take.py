from pathlib import Path

import pytest

from studio.reels_take import ReelsTake, ReelsTakeError


@pytest.fixture
def mixed_path(tmp_path: Path) -> Path:
    """A take with all its parts, as the world's Reels mode saves it."""
    for name in ["reels-1.mp4", "reels-1.video.mp4", "reels-1.game.wav", "reels-1.voice.wav"]:
        (tmp_path / name).write_bytes(b"part")
    return tmp_path / "reels-1.mp4"


def test_finds_the_parts_next_to_the_take(mixed_path: Path) -> None:
    take = ReelsTake.from_mixed(mixed_path)

    names = (take.video_path.name, take.voice_path.name)
    assert names == ("reels-1.video.mp4", "reels-1.voice.wav")


def test_finds_the_game_sound(mixed_path: Path) -> None:
    game_audio_path = ReelsTake.from_mixed(mixed_path).game_audio_path

    assert game_audio_path == mixed_path.with_name("reels-1.game.wav")


def test_a_take_without_game_sound_still_works(mixed_path: Path) -> None:
    mixed_path.with_name("reels-1.game.wav").unlink()

    assert ReelsTake.from_mixed(mixed_path).game_audio_path is None


def test_a_take_without_music_has_none(mixed_path: Path) -> None:
    assert ReelsTake.from_mixed(mixed_path).music_path is None


def test_finds_the_music_chosen_for_the_take(mixed_path: Path) -> None:
    mixed_path.with_name("reels-1.music.wav").write_bytes(b"part")

    assert ReelsTake.from_mixed(mixed_path).music_path == mixed_path.with_name("reels-1.music.wav")


def test_a_take_without_voice_cannot_be_edited(mixed_path: Path) -> None:
    mixed_path.with_name("reels-1.voice.wav").unlink()

    with pytest.raises(ReelsTakeError, match="não tem narração"):
        ReelsTake.from_mixed(mixed_path)


def test_a_take_without_its_silent_picture_cannot_be_edited(mixed_path: Path) -> None:
    mixed_path.with_name("reels-1.video.mp4").unlink()

    with pytest.raises(ReelsTakeError, match="reels-1.video.mp4"):
        ReelsTake.from_mixed(mixed_path)


def test_a_missing_take_is_reported(tmp_path: Path) -> None:
    with pytest.raises(ReelsTakeError, match="não encontrado"):
        ReelsTake.from_mixed(tmp_path / "reels-9.mp4")
