import wave
from pathlib import Path

import numpy
import numpy.typing
from faster_whisper import WhisperModel

from studio.captions import Word

WHISPER_SAMPLE_RATE = 16000
"""Whisper was trained on 16 kHz audio and only accepts samples at that rate."""
INT16_FULL_SCALE = 32768.0


class TranscriptionError(Exception):
    pass


class FasterWhisperWordTranscriber:
    """Speech to text with the time of every word, by Whisper on this machine. The first
    load downloads the model from Hugging Face; later loads read it from disk."""

    def __init__(self, model: WhisperModel, language: str) -> None:
        self._model = model
        self._language = language

    @classmethod
    def load(
        cls, model_name: str, language: str, device: str, compute_type: str
    ) -> "FasterWhisperWordTranscriber":
        try:
            model = WhisperModel(model_name, device=device, compute_type=compute_type)
        except (OSError, RuntimeError, ValueError) as error:
            raise TranscriptionError(f"O Whisper {model_name!r} não carregou: {error}") from error
        return cls(model, language)

    def transcribe(self, audio_path: Path) -> list[Word]:
        """word_timestamps finds where each word starts and ends; the VAD filter skips the
        silences, where Whisper would otherwise make up words. The samples are handed over
        ready, because faster-whisper's own file reader breaks with the installed PyAV."""
        samples = read_whisper_samples(audio_path)
        try:
            segments, _ = self._model.transcribe(
                samples, language=self._language, word_timestamps=True, vad_filter=True
            )
            return [
                Word(word.word.strip(), round(word.start, 3), round(word.end, 3))
                for segment in segments
                for word in segment.words or []
                if word.word.strip()
            ]
        except RuntimeError as error:
            raise TranscriptionError(f"O Whisper não conseguiu transcrever: {error}") from error


def read_whisper_samples(wav_path: Path) -> numpy.typing.NDArray[numpy.float32]:
    """A 16-bit WAV as float samples from -1 to 1, mono, at 16 kHz. Stereo is averaged and
    other rates are resampled by linear interpolation, enough for speech recognition."""
    with wave.open(str(wav_path), "rb") as wav_file:
        if wav_file.getsampwidth() != 2:
            raise TranscriptionError(f"{wav_path.name} precisa ser um WAV de 16 bits")
        channel_count = wav_file.getnchannels()
        sample_rate = wav_file.getframerate()
        pcm = wav_file.readframes(wav_file.getnframes())
    samples = numpy.frombuffer(pcm, dtype="<i2").astype(numpy.float32) / INT16_FULL_SCALE
    mono = samples.reshape(-1, channel_count).mean(axis=1)
    if sample_rate == WHISPER_SAMPLE_RATE:
        return mono.astype(numpy.float32)
    duration_seconds = len(mono) / sample_rate
    target_times = numpy.arange(round(duration_seconds * WHISPER_SAMPLE_RATE)) / WHISPER_SAMPLE_RATE
    source_times = numpy.arange(len(mono)) / sample_rate
    resampled: numpy.typing.NDArray[numpy.float32] = numpy.interp(
        target_times, source_times, mono
    ).astype(numpy.float32)
    return resampled
