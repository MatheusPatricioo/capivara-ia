import wave
from pathlib import Path

import pytest

from studio.narration_audio import RecordedAudio, align_to_clip, save_wav

SAMPLE_RATE = 10
"""Ten samples per second keeps the byte counts easy to read."""


@pytest.fixture
def two_seconds() -> RecordedAudio:
    samples = bytes(range(1, 41))
    return RecordedAudio(samples, SAMPLE_RATE)


def test_knows_its_duration(two_seconds: RecordedAudio) -> None:
    assert two_seconds.duration_seconds == 2.0


def test_cuts_what_was_recorded_before_the_clip_appeared(two_seconds: RecordedAudio) -> None:
    aligned = align_to_clip(two_seconds, playback_offset_seconds=0.5, clip_seconds=1.5)

    assert aligned.pcm == two_seconds.pcm[10:]


def test_fills_with_silence_when_the_clip_started_before_the_recording(
    two_seconds: RecordedAudio,
) -> None:
    aligned = align_to_clip(two_seconds, playback_offset_seconds=-0.2, clip_seconds=2.2)

    assert aligned.pcm == bytes(4) + two_seconds.pcm


def test_cuts_the_end_to_the_clip_length(two_seconds: RecordedAudio) -> None:
    aligned = align_to_clip(two_seconds, playback_offset_seconds=0.0, clip_seconds=1.0)

    assert aligned.duration_seconds == 1.0


def test_fills_the_end_with_silence_when_the_recording_stopped_early(
    two_seconds: RecordedAudio,
) -> None:
    aligned = align_to_clip(two_seconds, playback_offset_seconds=0.0, clip_seconds=3.0)

    assert aligned.pcm.endswith(bytes(20))


def test_never_splits_a_sample_in_half(two_seconds: RecordedAudio) -> None:
    aligned = align_to_clip(two_seconds, playback_offset_seconds=0.149, clip_seconds=1.0)

    assert len(aligned.pcm) % 2 == 0


def test_saves_a_mono_16_bit_wav(two_seconds: RecordedAudio, tmp_path: Path) -> None:
    wav_path = tmp_path / "take.wav"

    save_wav(two_seconds, wav_path)

    with wave.open(str(wav_path), "rb") as wav_file:
        assert (wav_file.getnchannels(), wav_file.getsampwidth(), wav_file.getframerate()) == (
            1,
            2,
            SAMPLE_RATE,
        )
