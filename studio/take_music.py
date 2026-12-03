"""Where a Reels take keeps its whole song and the piece of it that plays.

The whole song sits next to the take (reels-<moment>.music-full.wav), so the piece can be
chosen again without losing the rest of it, and the piece chosen is saved in the clip's
folder (musica.json) for the review screen to show. Both the import and the review's
sound changes write them.
"""

import json
from pathlib import Path

from studio.export_commands import MusicPiece
from studio.reels_take import ReelsTake

FULL_MUSIC_SUFFIX = ".music-full.wav"
MUSIC_CUT_FILE_NAME = "musica.json"


def full_music_path(take: ReelsTake) -> Path:
    return take.mixed_path.with_name(take.mixed_path.stem + FULL_MUSIC_SUFFIX)


def load_music_cut(folder_path: Path) -> MusicPiece | None:
    """The piece saved by the last cut, or None (never cut, or the file is unreadable)."""
    path = folder_path / MUSIC_CUT_FILE_NAME
    if not path.is_file():
        return None
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
        return MusicPiece(float(saved["de"]), float(saved["ate"]), float(saved["em"]))
    except (ValueError, KeyError, TypeError):
        return None


def save_music_cut(folder_path: Path, piece: MusicPiece) -> None:
    folder_path.mkdir(parents=True, exist_ok=True)
    saved = {"de": piece.start_seconds, "ate": piece.end_seconds, "em": piece.delay_seconds}
    (folder_path / MUSIC_CUT_FILE_NAME).write_bytes(json.dumps(saved).encode("utf-8"))


def forget_music_cut(folder_path: Path) -> None:
    (folder_path / MUSIC_CUT_FILE_NAME).unlink(missing_ok=True)
