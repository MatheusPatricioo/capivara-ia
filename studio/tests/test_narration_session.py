import wave
from pathlib import Path

import pytest

from studio.clip_folder import ClipFolder
from studio.narration_audio import RecordedAudio
from studio.narration_session import NarrationSession
from studio.playback_clock import ClockReading

SAMPLE_RATE = 100
CLIP_SECONDS = 2.0
RECORDING_STARTED_AT = 50.0


class FakePlayer:
    """The clip appeared 0.3 s after the recording started."""

    def __init__(self, readings: list[ClockReading]) -> None:
        self.readings = readings
        self.played: list[tuple[Path, bool]] = []

    def play(self, video_path: Path, muted: bool) -> list[ClockReading]:
        self.played.append((video_path, muted))
        return self.readings


class FakeRecorder:
    """Three seconds of a constant sample."""

    def __init__(self) -> None:
        self.is_recording = False

    def start(self) -> float:
        self.is_recording = True
        return RECORDING_STARTED_AT

    def stop(self) -> RecordedAudio:
        self.is_recording = False
        return RecordedAudio(b"\x01\x00" * SAMPLE_RATE * 3, SAMPLE_RATE)


class FakePreviewMaker:
    def make_preview(self, clip_path: Path, narration_path: Path, output_path: Path) -> None:
        output_path.write_bytes(b"preview")


class BrokenPlayer:
    def play(self, video_path: Path, muted: bool) -> list[ClockReading]:
        raise RuntimeError("ffplay crashed")


@pytest.fixture
def folder(tmp_path: Path) -> ClipFolder:
    return ClipFolder(tmp_path / "clip.mp4", tmp_path / "clipes")


@pytest.fixture
def player() -> FakePlayer:
    return FakePlayer([ClockReading(RECORDING_STARTED_AT + 0.5, 0.2)])


@pytest.fixture
def recorder() -> FakeRecorder:
    return FakeRecorder()


@pytest.fixture
def announcements() -> list[str]:
    return []


@pytest.fixture
def session(
    folder: ClipFolder, player: FakePlayer, recorder: FakeRecorder, announcements: list[str]
) -> NarrationSession:
    return NarrationSession(
        folder, CLIP_SECONDS, player, recorder, FakePreviewMaker(), announce=announcements.append
    )


def wav_seconds(path: Path) -> float:
    with wave.open(str(path), "rb") as wav_file:
        return wav_file.getnframes() / wav_file.getframerate()


def test_counts_down_from_three_before_recording(
    session: NarrationSession, announcements: list[str]
) -> None:
    session.record_take()

    assert announcements[:3] == ["3...", "2...", "1..."]


def test_measures_how_late_the_clip_appeared(session: NarrationSession) -> None:
    take = session.record_take()

    assert take.playback_offset_seconds == pytest.approx(0.3)


def test_saves_the_take_as_long_as_the_clip(session: NarrationSession) -> None:
    take = session.record_take()

    assert wav_seconds(take.path) == CLIP_SECONDS


def test_keeps_every_take(session: NarrationSession) -> None:
    session.record_take()
    second_take = session.record_take()

    assert second_take.path.name == "narracao-take-2.wav"


def test_plays_the_clip_muted_when_asked(session: NarrationSession, player: FakePlayer) -> None:
    session.record_take(muted=True)

    assert player.played[0][1] is True


def test_without_a_clock_the_take_is_kept_as_recorded(
    folder: ClipFolder, recorder: FakeRecorder
) -> None:
    session = NarrationSession(folder, CLIP_SECONDS, FakePlayer([]), recorder, FakePreviewMaker())

    assert session.record_take().playback_offset_seconds == 0.0


def test_stops_the_microphone_even_when_the_player_fails(
    folder: ClipFolder, recorder: FakeRecorder
) -> None:
    session = NarrationSession(folder, CLIP_SECONDS, BrokenPlayer(), recorder, FakePreviewMaker())

    with pytest.raises(RuntimeError):
        session.record_take()

    assert recorder.is_recording is False


def test_previews_the_clip_with_the_take(
    session: NarrationSession, player: FakePlayer, folder: ClipFolder
) -> None:
    take = session.record_take()

    session.preview(take)

    assert player.played[-1] == (folder.preview_path, False)


def test_the_accepted_take_becomes_the_narration(
    session: NarrationSession, folder: ClipFolder
) -> None:
    take = session.record_take()

    session.accept(take)

    assert folder.narration_path.read_bytes() == take.path.read_bytes()


def test_accepting_removes_the_preview(session: NarrationSession, folder: ClipFolder) -> None:
    take = session.record_take()
    session.preview(take)

    session.accept(take)

    assert not folder.preview_path.exists()
