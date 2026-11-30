"""A take recorded in the world's Reels mode, and the parts saved next to it.

The world saves reels-<moment>.mp4 (picture, game sound and voice already mixed) and keeps
its parts beside it: .video.mp4 (the picture, silent), .game.wav (the game sound) and
.voice.wav (her creator's voice, only when the microphone was on at some point). All of
them start at the same instant, so the voice is already in sync with the picture.
"""

from dataclasses import dataclass
from pathlib import Path

VIDEO_SUFFIX = ".video.mp4"
GAME_AUDIO_SUFFIX = ".game.wav"
VOICE_SUFFIX = ".voice.wav"


class ReelsTakeError(Exception):
    pass


@dataclass(frozen=True)
class ReelsTake:
    mixed_path: Path
    video_path: Path
    game_audio_path: Path | None
    """None when the take had no game sound."""
    voice_path: Path

    @classmethod
    def from_mixed(cls, mixed_path: Path) -> "ReelsTake":
        """The take given its final MP4 (reels-<moment>.mp4). Fails, in Portuguese, when a
        part needed for the edit is missing."""
        if not mixed_path.is_file():
            raise ReelsTakeError(f"Take não encontrado: {mixed_path}")
        video_path = _part(mixed_path, VIDEO_SUFFIX)
        if not video_path.is_file():
            raise ReelsTakeError(
                f"Falta {video_path.name}: grave o take no modo Reels do mundo, "
                "que guarda as partes."
            )
        voice_path = _part(mixed_path, VOICE_SUFFIX)
        if not voice_path.is_file():
            raise ReelsTakeError(
                f"Falta {voice_path.name}: este take não tem narração (ligue o microfone com P)."
            )
        game_audio_path = _part(mixed_path, GAME_AUDIO_SUFFIX)
        return cls(
            mixed_path,
            video_path,
            game_audio_path if game_audio_path.is_file() else None,
            voice_path,
        )

    @classmethod
    def parts_for(cls, mixed_path: Path, has_game_audio: bool = True) -> "ReelsTake":
        """Where a new take's parts go (for a take being written, so nothing is checked)."""
        return cls(
            mixed_path,
            _part(mixed_path, VIDEO_SUFFIX),
            _part(mixed_path, GAME_AUDIO_SUFFIX) if has_game_audio else None,
            _part(mixed_path, VOICE_SUFFIX),
        )


def _part(mixed_path: Path, suffix: str) -> Path:
    return mixed_path.with_name(mixed_path.stem + suffix)
