"""The recorded voice, as 16-bit mono PCM, and how a take is lined up with the clip."""

import wave
from dataclasses import dataclass
from pathlib import Path

BYTES_PER_SAMPLE = 2
MONO = 1


@dataclass(frozen=True)
class RecordedAudio:
    """16-bit mono PCM samples (little endian) at sample_rate Hz."""

    pcm: bytes
    sample_rate: int

    @property
    def duration_seconds(self) -> float:
        return len(self.pcm) / BYTES_PER_SAMPLE / self.sample_rate


def align_to_clip(
    audio: RecordedAudio, playback_offset_seconds: float, clip_seconds: float
) -> RecordedAudio:
    """The take as if it had started with the clip's first frame and lasted as long as it.

    playback_offset_seconds is how long after the recording started the clip appeared:
    those first samples are cut. If the clip started before the recording (a negative
    offset), silence fills the beginning instead. The end is cut or filled with silence
    to the clip's length, so the narration and the video always line up.
    """
    offset_bytes = _seconds_to_bytes(playback_offset_seconds, audio.sample_rate)
    if offset_bytes >= 0:
        pcm = audio.pcm[offset_bytes:]
    else:
        pcm = bytes(-offset_bytes) + audio.pcm
    clip_bytes = _seconds_to_bytes(clip_seconds, audio.sample_rate)
    pcm = pcm[:clip_bytes].ljust(clip_bytes, b"\x00")
    return RecordedAudio(pcm, audio.sample_rate)


def save_wav(audio: RecordedAudio, path: Path) -> None:
    with wave.open(str(path), "wb") as wav_file:
        wav_file.setnchannels(MONO)
        wav_file.setsampwidth(BYTES_PER_SAMPLE)
        wav_file.setframerate(audio.sample_rate)
        wav_file.writeframes(audio.pcm)


def _seconds_to_bytes(seconds: float, sample_rate: int) -> int:
    """Always a whole number of samples, so a 16-bit sample is never split in half."""
    return round(seconds * sample_rate) * BYTES_PER_SAMPLE
