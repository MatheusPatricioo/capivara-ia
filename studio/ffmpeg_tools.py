"""ffmpeg, ffplay and ffprobe, run as separate programs."""

import subprocess
import threading
import time
from pathlib import Path
from typing import IO

from studio.finalizing import ToolOutput
from studio.playback_clock import ClockReading, parse_clip_seconds

# Tall enough to see the clip well on a 1080p screen, keeping 9:16.
PLAYER_HEIGHT = 900
PLAYER_WIDTH = PLAYER_HEIGHT * 9 // 16
WINDOW_TITLE = "Estudio da Capivara"


class StudioToolError(Exception):
    """ffmpeg, ffplay or ffprobe failed or could not be found."""


def probe_duration_seconds(ffprobe_path: str, video_path: Path) -> float:
    output = _run(
        [
            ffprobe_path,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(video_path),
        ]
    )
    try:
        return float(output.strip())
    except ValueError as error:
        raise StudioToolError(f"ffprobe gave no duration for {video_path}") from error


class FfplayClipPlayer:
    """Shows a video in its own window with ffplay and reads its clock while it plays."""

    def __init__(self, ffplay_path: str) -> None:
        self._ffplay_path = ffplay_path

    def play(self, video_path: Path, muted: bool) -> list[ClockReading]:
        arguments = [
            self._ffplay_path,
            "-autoexit",
            "-hide_banner",
            "-window_title",
            WINDOW_TITLE,
            "-x",
            str(PLAYER_WIDTH),
            "-y",
            str(PLAYER_HEIGHT),
        ]
        if muted:
            arguments.append("-an")
        arguments.append(str(video_path))
        try:
            process = subprocess.Popen(arguments, stderr=subprocess.PIPE, stdout=subprocess.DEVNULL)
        except OSError as error:
            raise StudioToolError(f"ffplay could not start: {error}") from error
        readings: list[ClockReading] = []
        assert process.stderr is not None
        reader = threading.Thread(target=_read_clock, args=(process.stderr, readings), daemon=True)
        reader.start()
        process.wait()
        reader.join()
        return readings


def _read_clock(stderr: IO[bytes], readings: list[ClockReading]) -> None:
    """ffplay ends each status line with a carriage return, not a new line, so the stream is
    split by hand on both."""
    pending = b""
    while chunk := stderr.read1(4096):  # type: ignore[attr-defined]
        wall_seconds = time.monotonic()
        pending += chunk
        *lines, pending = pending.replace(b"\r", b"\n").split(b"\n")
        for line in lines:
            clip_seconds = parse_clip_seconds(line.decode("utf-8", errors="replace"))
            if clip_seconds is not None:
                readings.append(ClockReading(wall_seconds, clip_seconds))


class FfmpegPreviewMaker:
    """The clip's picture with only the narration as sound, copied without re-encoding."""

    def __init__(self, ffmpeg_path: str) -> None:
        self._ffmpeg_path = ffmpeg_path

    def make_preview(self, clip_path: Path, narration_path: Path, output_path: Path) -> None:
        _run(
            [
                self._ffmpeg_path,
                "-y",
                "-v",
                "error",
                "-i",
                str(clip_path),
                "-i",
                str(narration_path),
                "-map",
                "0:v",
                "-map",
                "1:a",
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-shortest",
                str(output_path),
            ]
        )


class SubprocessRunner:
    """Runs ffmpeg and ffprobe for the export, in the given folder."""

    def run(self, arguments: list[str], cwd: Path | None = None) -> ToolOutput:
        try:
            result = subprocess.run(
                arguments, capture_output=True, text=True, encoding="utf-8", errors="replace",
                cwd=cwd, check=False,
            )  # fmt: skip
        except OSError as error:
            raise StudioToolError(f"{arguments[0]} could not start: {error}") from error
        if result.returncode != 0:
            raise StudioToolError(f"{arguments[0]} failed: {result.stderr.strip()[-2000:]}")
        return ToolOutput(result.stdout, result.stderr)


def _run(arguments: list[str]) -> str:
    try:
        result = subprocess.run(arguments, capture_output=True, text=True, check=False)
    except OSError as error:
        raise StudioToolError(f"{arguments[0]} could not start: {error}") from error
    if result.returncode != 0:
        raise StudioToolError(f"{arguments[0]} failed: {result.stderr.strip()}")
    return result.stdout
