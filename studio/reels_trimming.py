"""Cuts the start and the end of an edited Reels video, as chosen on the review screen's
ruler (to leave out a click, a false start, a long silence at the end).

The first cut keeps the uncut video as final-completo.mp4, and every cut starts from it:
choosing a smaller cut later brings back what an earlier one took away.
"""

import shutil
from collections.abc import Callable
from pathlib import Path

from studio import export_commands
from studio.finalizing import ToolRunner

FINAL_FILE_NAME = "final.mp4"
FULL_VIDEO_FILE_NAME = "final-completo.mp4"
MIN_REELS_SECONDS = 3.0
"""Instagram refuses a Reels video shorter than this."""


class TrimmingError(Exception):
    """Raised, in Portuguese, when the cut cannot be made."""


def trim_final_video(
    folder_path: Path,
    start_cut_seconds: float,
    end_cut_seconds: float,
    probe_duration: Callable[[Path], float],
    ffmpeg_path: str,
    runner: ToolRunner,
) -> Path:
    """Returns the path of the cut final.mp4."""
    if start_cut_seconds < 0 or end_cut_seconds < 0:
        raise TrimmingError("O corte não pode ser negativo.")
    final_path = folder_path / FINAL_FILE_NAME
    full_path = _keep_full_video(folder_path, final_path)
    kept_seconds = probe_duration(full_path) - start_cut_seconds - end_cut_seconds
    if kept_seconds < MIN_REELS_SECONDS:
        raise TrimmingError(
            f"Sobrariam {kept_seconds:.1f} s: o Reels precisa de pelo menos "
            f"{MIN_REELS_SECONDS:.0f} s."
        )
    if start_cut_seconds == 0 and end_cut_seconds == 0:
        shutil.copyfile(full_path, final_path)
        return final_path
    runner.run(
        export_commands.trim_video(
            ffmpeg_path, full_path, final_path, start_cut_seconds, kept_seconds
        )
    )
    return final_path


def _keep_full_video(folder_path: Path, final_path: Path) -> Path:
    """A copy, not a move: if the cut fails, final.mp4 is still there."""
    full_path = folder_path / FULL_VIDEO_FILE_NAME
    if full_path.is_file():
        return full_path
    if not final_path.is_file():
        raise TrimmingError(f"Não encontrei o vídeo final em {final_path}")
    shutil.copyfile(final_path, full_path)
    return full_path
