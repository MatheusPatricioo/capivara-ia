"""The automatic edit of a Reels take, as a workflow of four steps:

1. the scene: the take's picture with only the game sound (its voice is set apart);
2. the narration: the take's voice, already in sync, becomes the clip's narracao.wav;
3. the captions: Whisper writes palavras.json and legenda.srt, unless legenda.srt already
   exists (it may hold her creator's corrections);
4. the export and its check: final.mp4 with the voice at about -14 LUFS and TikTok-style
   captions burned in, then a few frames to confirm the captions are readable and inside
   the area the apps leave free.

Everything goes to the clip's folder in the clips folder; the take and its parts are only
read.
"""

import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from studio import export_commands
from studio.caption_check import CaptionCheck, check_captions
from studio.captioning import WordTranscriber, captions_path, write_captions
from studio.clip_folder import ClipFolder
from studio.finalizing import ExportTools, FinalizedClip, ToolRunner, finalize_clip
from studio.reels_take import ReelsTake

SCENE_FILE_NAME = "cena.mp4"


@dataclass(frozen=True)
class EditedReels:
    finalized: FinalizedClip
    checks: list[CaptionCheck]
    transcribed: bool
    """False when an existing legenda.srt was kept."""

    @property
    def passed(self) -> bool:
        return all(check.passed for check in self.checks)


def edit_reels_take(
    take: ReelsTake,
    folder: ClipFolder,
    clip_seconds: float,
    load_transcriber: Callable[[], WordTranscriber],
    tools: ExportTools,
    runner: ToolRunner,
    redo_captions: bool = False,
    cover_at_seconds: float | None = None,
) -> EditedReels:
    """load_transcriber is only called when the captions must be written: loading Whisper
    takes a while."""
    folder.create()
    scene_path = _prepare_scene(take, folder, tools, runner)
    shutil.copyfile(take.voice_path, folder.narration_path)
    transcribed = _write_captions_if_needed(folder, load_transcriber, redo_captions)
    finalized = finalize_clip(
        folder, clip_seconds, tools, runner, cover_at_seconds, scene_path=scene_path
    )
    checks = check_captions(folder.path, finalized.video_path, finalized.captions, tools, runner)
    return EditedReels(finalized, checks, transcribed)


def _prepare_scene(
    take: ReelsTake, folder: ClipFolder, tools: ExportTools, runner: ToolRunner
) -> Path:
    """Without game sound, the silent picture is already the scene."""
    if take.game_audio_path is None:
        return take.video_path
    scene_path = folder.path / SCENE_FILE_NAME
    runner.run(
        export_commands.mux_scene(
            tools.ffmpeg_path, take.video_path, take.game_audio_path, scene_path
        )
    )
    return scene_path


def _write_captions_if_needed(
    folder: ClipFolder, load_transcriber: Callable[[], WordTranscriber], redo_captions: bool
) -> bool:
    if captions_path(folder.path).is_file() and not redo_captions:
        return False
    write_captions(folder.path, folder.narration_path, load_transcriber(), overwrite=True)
    return True
