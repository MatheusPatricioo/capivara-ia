from pathlib import Path

import pytest

from studio.finalizing import ToolOutput
from studio.reels_trimming import TrimmingError, trim_final_video

FULL_SECONDS = 10.0
FINAL_BYTES = b"the captioned video"


class FakeFfmpeg:
    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def run(self, arguments: list[str], cwd: Path | None = None) -> ToolOutput:
        self.calls.append(arguments)
        Path(arguments[-1]).write_bytes(b"cut video")
        return ToolOutput("", "")


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    (tmp_path / "final.mp4").write_bytes(FINAL_BYTES)
    return tmp_path


@pytest.fixture
def ffmpeg() -> FakeFfmpeg:
    return FakeFfmpeg()


def trim(folder: Path, ffmpeg: FakeFfmpeg, start_cut: float, end_cut: float) -> Path:
    return trim_final_video(folder, start_cut, end_cut, lambda path: FULL_SECONDS, "ffmpeg", ffmpeg)


def test_keeps_the_uncut_video(folder: Path, ffmpeg: FakeFfmpeg) -> None:
    trim(folder, ffmpeg, 0.3, 0.5)

    assert (folder / "final-completo.mp4").read_bytes() == FINAL_BYTES


def test_cuts_from_the_start_and_keeps_the_rest(folder: Path, ffmpeg: FakeFfmpeg) -> None:
    trim(folder, ffmpeg, 0.3, 0.5)

    command = " ".join(ffmpeg.calls[0])
    assert "-ss 0.300" in command and "-t 9.200" in command


def test_writes_the_cut_over_the_final_video(folder: Path, ffmpeg: FakeFfmpeg) -> None:
    final_path = trim(folder, ffmpeg, 0.3, 0.5)

    assert final_path.read_bytes() == b"cut video"


def test_a_second_cut_starts_from_the_uncut_video(folder: Path, ffmpeg: FakeFfmpeg) -> None:
    trim(folder, ffmpeg, 1.0, 1.0)

    trim(folder, ffmpeg, 0.2, 0.0)

    assert str(folder / "final-completo.mp4") in ffmpeg.calls[1]


def test_no_cut_brings_back_the_uncut_video(folder: Path, ffmpeg: FakeFfmpeg) -> None:
    trim(folder, ffmpeg, 1.0, 1.0)

    final_path = trim(folder, ffmpeg, 0.0, 0.0)

    assert final_path.read_bytes() == FINAL_BYTES


def test_a_cut_leaving_less_than_three_seconds_is_refused(folder: Path, ffmpeg: FakeFfmpeg) -> None:
    with pytest.raises(TrimmingError):
        trim(folder, ffmpeg, 4.0, 4.0)


def test_a_negative_cut_is_refused(folder: Path, ffmpeg: FakeFfmpeg) -> None:
    with pytest.raises(TrimmingError):
        trim(folder, ffmpeg, -1.0, 0.0)


def test_without_final_video_there_is_nothing_to_cut(tmp_path: Path, ffmpeg: FakeFfmpeg) -> None:
    with pytest.raises(TrimmingError):
        trim(tmp_path, ffmpeg, 0.3, 0.0)
