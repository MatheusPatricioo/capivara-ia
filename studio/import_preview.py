"""A quick preview of an import, before it becomes a take and is captioned: the joined
video with the narration, the video's sound and the music mixed as in the final video, so
her creator hears whether they fit together. No captions, no Whisper, no take in the
clips folder.

The preview is made in its own folder (preview_dir), emptied each time: the parts of the
import go there, then a light Ogg Theora (previa.ogv), the format Godot plays. Captioning
later imports again, into the clips folder, from the same files.
"""

import shutil
from datetime import datetime
from pathlib import Path

from studio import export_commands
from studio.export_commands import BackgroundMusic
from studio.finalizing import ToolRunner
from studio.mix_levels import MixLevels
from studio.reels_importing import ImportSources, MediaTools, import_take, plan_import

PREVIEW_FILE_NAME = "previa.ogv"
SCENE_FILE_NAME = "cena.mp4"


def make_import_preview(
    sources: ImportSources,
    preview_dir: Path,
    tools: MediaTools,
    runner: ToolRunner,
    levels: MixLevels | None = None,
) -> Path:
    """Writes the preview in preview_dir (emptied first) and returns its path."""
    plan = plan_import(sources, tools, runner)
    shutil.rmtree(preview_dir, ignore_errors=True)
    take = import_take(sources, preview_dir, datetime.now(), tools, runner)
    scene_path = take.video_path
    if take.game_audio_path is not None:
        scene_path = preview_dir / SCENE_FILE_NAME
        runner.run(
            export_commands.mux_scene(
                tools.ffmpeg_path, take.video_path, take.game_audio_path, scene_path
            )
        )
    music = None if take.music_path is None else BackgroundMusic(take.music_path, plan.seconds)
    preview_path = preview_dir / PREVIEW_FILE_NAME
    runner.run(
        export_commands.render_import_preview(
            tools.ffmpeg_path,
            scene_path,
            take.voice_path,
            take.game_audio_path is not None,
            preview_path,
            music,
            levels,
        )
    )
    return preview_path
