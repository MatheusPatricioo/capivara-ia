"""Recording the creator's narration over a clip: countdown, play and record, line up, save."""

import logging
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from studio.clip_folder import ClipFolder
from studio.narration_audio import RecordedAudio, align_to_clip, save_wav
from studio.playback_clock import ClockReading, playback_started_at

logger = logging.getLogger(__name__)

COUNTDOWN_SECONDS = 3


class ClipPlayer(Protocol):
    def play(self, video_path: Path, muted: bool) -> list[ClockReading]:
        """Shows the video until it ends and returns the clock readings seen meanwhile."""
        ...


class Recorder(Protocol):
    def start(self) -> float:
        """Starts recording and returns when it started (time.monotonic)."""
        ...

    def stop(self) -> RecordedAudio: ...


class PreviewMaker(Protocol):
    def make_preview(self, clip_path: Path, narration_path: Path, output_path: Path) -> None:
        """The clip with this narration as its sound, to watch before accepting."""
        ...


@dataclass(frozen=True)
class Take:
    path: Path
    playback_offset_seconds: float
    """How long after the recording started the clip appeared (cut from the take)."""


class NarrationSession:
    """One clip in the studio. Every take is kept as narracao-take-N.wav; the accepted one
    is copied to narracao.wav, which the next steps (captions, export) use."""

    def __init__(
        self,
        folder: ClipFolder,
        clip_seconds: float,
        player: ClipPlayer,
        recorder: Recorder,
        preview_maker: PreviewMaker,
        announce: Callable[[str], None] = print,
        wait_one_second: Callable[[], None] = lambda: None,
    ) -> None:
        self._folder = folder
        self._clip_seconds = clip_seconds
        self._player = player
        self._recorder = recorder
        self._preview_maker = preview_maker
        self._announce = announce
        self._wait_one_second = wait_one_second

    def record_take(self, muted: bool = False) -> Take:
        self._folder.create()
        self._count_down()
        recording_started_at = self._recorder.start()
        try:
            readings = self._player.play(self._folder.clip_path, muted)
        finally:
            audio = self._recorder.stop()
        offset = self._playback_offset(recording_started_at, readings)
        take_path = self._folder.next_take_path()
        save_wav(align_to_clip(audio, offset, self._clip_seconds), take_path)
        return Take(take_path, offset)

    def preview(self, take: Take) -> None:
        """Plays the clip with the take as its sound."""
        preview_path = self._folder.preview_path
        self._preview_maker.make_preview(self._folder.clip_path, take.path, preview_path)
        self._player.play(preview_path, muted=False)

    def accept(self, take: Take) -> Path:
        shutil.copyfile(take.path, self._folder.narration_path)
        self._folder.preview_path.unlink(missing_ok=True)
        return self._folder.narration_path

    def _count_down(self) -> None:
        for second in range(COUNTDOWN_SECONDS, 0, -1):
            self._announce(f"{second}...")
            self._wait_one_second()
        self._announce("Gravando! Comece a narrar quando o clipe aparecer na janela.")

    def _playback_offset(self, recording_started_at: float, readings: list[ClockReading]) -> float:
        """Without a single clock reading the take is kept as recorded (offset 0)."""
        started_at = playback_started_at(readings)
        if started_at is None:
            logger.warning("The player reported no clock: the take is not lined up")
            return 0.0
        return started_at - recording_started_at
