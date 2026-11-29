import time
from typing import Any

import sounddevice

from studio.narration_audio import MONO, RecordedAudio

# A voice for a video: 48 kHz is the rate video audio uses, so nothing is resampled later.
NARRATION_SAMPLE_RATE = 48000
PCM_DTYPE = "int16"


class MicrophoneError(Exception):
    pass


class SounddeviceRecorder:
    """Records the default input device of Windows between start and stop. The sound card
    calls _keep_block from its own thread with each new block of samples."""

    def __init__(self) -> None:
        self._blocks: list[bytes] = []
        self._stream: sounddevice.RawInputStream | None = None

    def start(self) -> float:
        self._blocks = []
        try:
            self._stream = sounddevice.RawInputStream(
                samplerate=NARRATION_SAMPLE_RATE,
                channels=MONO,
                dtype=PCM_DTYPE,
                callback=self._keep_block,
            )
            self._stream.start()
        except sounddevice.PortAudioError as error:
            self._stream = None
            raise MicrophoneError(f"O microfone não abriu: {error}") from error
        return time.monotonic()

    def stop(self) -> RecordedAudio:
        if self._stream is not None:
            self._stream.stop()
            self._stream.close()
            self._stream = None
        return RecordedAudio(b"".join(self._blocks), NARRATION_SAMPLE_RATE)

    def _keep_block(self, block: Any, frame_count: int, timing: Any, status: Any) -> None:
        self._blocks.append(bytes(block))
