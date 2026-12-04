from pathlib import Path

import pytest

from studio.import_preview import PREVIEW_FILE_NAME, SCENE_FILE_NAME, make_import_preview
from studio.reels_importing import ImportSources, MediaPiece, MediaTools
from studio.tests.test_reels_importing import FakeRunner

TOOLS = MediaTools("ffmpeg", "ffprobe")


@pytest.fixture
def recordings(tmp_path: Path) -> ImportSources:
    """A video and a narration recorded apart, both 8 s long."""
    video_path = tmp_path / "passeio.mov"
    voice_path = tmp_path / "voz.m4a"
    for path in [video_path, voice_path]:
        path.write_bytes(b"recording")
    return ImportSources((MediaPiece(video_path),), (MediaPiece(voice_path),))


@pytest.fixture
def preview_dir(tmp_path: Path) -> Path:
    return tmp_path / "previa"


def test_the_preview_is_written_in_its_folder(recordings: ImportSources, preview_dir: Path) -> None:
    preview_path = make_import_preview(recordings, preview_dir, TOOLS, FakeRunner())

    assert preview_path == preview_dir / PREVIEW_FILE_NAME


def test_an_old_preview_is_cleared_first(recordings: ImportSources, preview_dir: Path) -> None:
    preview_dir.mkdir()
    old_part = preview_dir / "reels-velho.video.mp4"
    old_part.write_bytes(b"old")

    make_import_preview(recordings, preview_dir, TOOLS, FakeRunner())

    assert not old_part.exists()


def test_the_video_sound_plays_under_the_narration(
    recordings: ImportSources, preview_dir: Path
) -> None:
    runner = FakeRunner()

    preview_path = make_import_preview(recordings, preview_dir, TOOLS, runner)

    assert str(preview_dir / SCENE_FILE_NAME) in runner.command_writing(preview_path)


def test_a_silent_video_is_previewed_with_the_narration_alone(
    recordings: ImportSources, preview_dir: Path
) -> None:
    runner = FakeRunner(video_has_sound=False)

    preview_path = make_import_preview(recordings, preview_dir, TOOLS, runner)

    assert str(preview_dir / SCENE_FILE_NAME) not in runner.command_writing(preview_path)
