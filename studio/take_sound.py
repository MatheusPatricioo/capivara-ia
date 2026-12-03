"""Changes to the sound of a Reels take already made, from the review screen: a new song,
no song, a piece of the song, and the volumes.

The whole song is kept next to the take (reels-<moment>.music-full.wav), so the piece that
plays can be chosen again and again, longer or shorter, without losing the rest of it. The
take's music part (reels-<moment>.music.wav) is that piece, as long as the take, and the
piece chosen is saved in the clip's folder (musica.json) for the review screen to show.
"""

import json
import shutil
from dataclasses import dataclass, replace
from pathlib import Path

from studio import export_commands
from studio.export_commands import MusicPiece
from studio.finalizing import ToolRunner
from studio.mix_levels import MixLevels, load_mix_levels, save_mix_levels
from studio.reels_importing import MediaTools, ReelsImportError, duration_seconds
from studio.reels_take import MUSIC_SUFFIX, ReelsTake

FULL_MUSIC_SUFFIX = ".music-full.wav"
MUSIC_CUT_FILE_NAME = "musica.json"


@dataclass(frozen=True)
class MusicCut:
    """The piece of the song that plays and where in the take it comes in. end_seconds
    None: to the song's end."""

    start_seconds: float = 0.0
    end_seconds: float | None = None
    delay_seconds: float = 0.0


@dataclass(frozen=True)
class SoundChange:
    """Her creator's changes to the sound of a take already made. None keeps it as it is."""

    music_path: Path | None = None
    """A new song, in place of the take's music (or as its first one)."""
    removes_music: bool = False
    voice_percent: int | None = None
    scene_percent: int | None = None
    music_percent: int | None = None
    music_cut: MusicCut | None = None
    """The piece of the song (the new one, or the take's) that plays."""


def change_sound(
    take: ReelsTake,
    folder_path: Path,
    change: SoundChange,
    tools: MediaTools,
    runner: ToolRunner,
) -> ReelsTake:
    """Swaps, cuts or removes the take's music and saves new levels in its clip folder, for
    the edit that follows. Returns the take as it is now."""
    if change.music_path is not None:
        take = _replace_music(take, folder_path, change, tools, runner)
    elif change.removes_music and take.music_path is not None:
        take = _remove_music(take, folder_path)
    elif change.music_cut is not None:
        take = _cut_take_music(take, folder_path, change.music_cut, tools, runner)
    _save_changed_levels(folder_path, change)
    return take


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


def _replace_music(
    take: ReelsTake, folder_path: Path, change: SoundChange, tools: MediaTools, runner: ToolRunner
) -> ReelsTake:
    song_path = change.music_path
    assert song_path is not None
    if not song_path.is_file():
        raise ReelsImportError(f"Arquivo não encontrado: {song_path}")
    song_seconds = duration_seconds(song_path, tools, runner)
    runner.run(
        export_commands.import_audio(
            tools.ffmpeg_path, song_path, full_music_path(take), song_seconds
        )
    )
    music_path = take.mixed_path.with_name(take.mixed_path.stem + MUSIC_SUFFIX)
    take = replace(take, music_path=music_path)
    cut = change.music_cut or MusicCut()
    return _write_piece(take, folder_path, cut, song_seconds, tools, runner)


def _cut_take_music(
    take: ReelsTake, folder_path: Path, cut: MusicCut, tools: MediaTools, runner: ToolRunner
) -> ReelsTake:
    if take.music_path is None:
        raise ReelsImportError("O take não tem música para cortar: escolha uma primeiro.")
    full_path = full_music_path(take)
    if not full_path.is_file():
        # The first cut of a take made before the whole song was kept: its music is all
        # there is of the song.
        shutil.copyfile(take.music_path, full_path)
    song_seconds = duration_seconds(full_path, tools, runner)
    return _write_piece(take, folder_path, cut, song_seconds, tools, runner)


def _write_piece(
    take: ReelsTake,
    folder_path: Path,
    cut: MusicCut,
    song_seconds: float,
    tools: MediaTools,
    runner: ToolRunner,
) -> ReelsTake:
    assert take.music_path is not None
    take_seconds = duration_seconds(take.video_path, tools, runner)
    piece = _checked_piece(cut, song_seconds, take_seconds)
    runner.run(
        export_commands.import_music_piece(
            tools.ffmpeg_path, full_music_path(take), take.music_path, take_seconds, piece
        )
    )
    _save_music_cut(folder_path, piece)
    return take


def _checked_piece(cut: MusicCut, song_seconds: float, take_seconds: float) -> MusicPiece:
    end = song_seconds if cut.end_seconds is None else min(cut.end_seconds, song_seconds)
    if cut.start_seconds < 0 or cut.start_seconds >= song_seconds:
        raise ReelsImportError(
            f"A música tem {song_seconds:.1f} s, mas começaria em {cut.start_seconds:.1f} s."
        )
    if end <= cut.start_seconds:
        raise ReelsImportError(
            f"A música terminaria em {end:.1f} s, antes de começar ({cut.start_seconds:.1f} s)."
        )
    if cut.delay_seconds < 0 or cut.delay_seconds >= take_seconds:
        raise ReelsImportError(
            f"O vídeo tem {take_seconds:.1f} s, mas a música entraria em {cut.delay_seconds:.1f} s."
        )
    return MusicPiece(cut.start_seconds, end, cut.delay_seconds)


def _save_music_cut(folder_path: Path, piece: MusicPiece) -> None:
    folder_path.mkdir(parents=True, exist_ok=True)
    saved = {"de": piece.start_seconds, "ate": piece.end_seconds, "em": piece.delay_seconds}
    (folder_path / MUSIC_CUT_FILE_NAME).write_bytes(json.dumps(saved).encode("utf-8"))


def _remove_music(take: ReelsTake, folder_path: Path) -> ReelsTake:
    assert take.music_path is not None
    take.music_path.unlink(missing_ok=True)
    full_music_path(take).unlink(missing_ok=True)
    (folder_path / MUSIC_CUT_FILE_NAME).unlink(missing_ok=True)
    return replace(take, music_path=None)


def _save_changed_levels(folder_path: Path, change: SoundChange) -> None:
    changed = [change.voice_percent, change.scene_percent, change.music_percent]
    if all(percent is None for percent in changed):
        return
    saved = load_mix_levels(folder_path)
    levels = MixLevels(
        saved.voice_percent if change.voice_percent is None else change.voice_percent,
        saved.scene_percent if change.scene_percent is None else change.scene_percent,
        saved.music_percent if change.music_percent is None else change.music_percent,
    )
    save_mix_levels(levels, folder_path)
