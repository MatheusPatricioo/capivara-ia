import wave
from pathlib import Path

import pytest

from studio.word_transcriber import TranscriptionError, read_whisper_samples


def write_wav(
    path: Path, frames: bytes, sample_rate: int, channels: int = 1, width: int = 2
) -> Path:
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(channels)
        wav_file.setsampwidth(width)
        wav_file.setframerate(sample_rate)
        wav_file.writeframes(frames)
    return path


def test_resamples_to_sixteen_thousand_samples_per_second(tmp_path: Path) -> None:
    one_second_at_48k = write_wav(tmp_path / "voz.wav", bytes(2 * 48000), 48000)

    assert len(read_whisper_samples(one_second_at_48k)) == 16000


def test_scales_samples_between_minus_one_and_one(tmp_path: Path) -> None:
    loudest_negative = (-32768).to_bytes(2, "little", signed=True)
    wav_path = write_wav(tmp_path / "voz.wav", loudest_negative * 16000, 16000)

    assert read_whisper_samples(wav_path)[0] == -1.0


def test_averages_the_two_channels_of_a_stereo_file(tmp_path: Path) -> None:
    left = (16384).to_bytes(2, "little", signed=True)
    right = (0).to_bytes(2, "little", signed=True)
    wav_path = write_wav(tmp_path / "voz.wav", (left + right) * 16000, 16000, channels=2)

    assert read_whisper_samples(wav_path)[0] == 0.25


def test_refuses_a_wav_that_is_not_16_bit(tmp_path: Path) -> None:
    eight_bit = write_wav(tmp_path / "voz.wav", bytes(16000), 16000, width=1)

    with pytest.raises(TranscriptionError, match="16 bits"):
        read_whisper_samples(eight_bit)
