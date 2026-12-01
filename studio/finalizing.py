"""The export: the clip with the narration, the voice at -14 LUFS, the captions burned in,
and a cover image. Everything goes to the clip's folder; the original is only read."""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from studio import export_commands
from studio.ass_captions import build_ass
from studio.caption_timing import timed_words
from studio.captioning import captions_path, words_path
from studio.captions import Word, load_words, parse_srt
from studio.clip_folder import ClipFolder
from studio.export_commands import BackgroundMusic
from studio.loudness import leveling_voice_filter, normalizing_filter, parse_measurement
from studio.mix_levels import MixLevels

FINAL_FILE_NAME = "final.mp4"
COVER_FILE_NAME = "capa.jpg"


@dataclass(frozen=True)
class ToolOutput:
    stdout: str
    stderr: str


class ToolRunner(Protocol):
    def run(self, arguments: list[str], cwd: Path | None = None) -> ToolOutput:
        """Runs a program and returns what it printed; raises when it fails."""
        ...


@dataclass(frozen=True)
class ExportTools:
    ffmpeg_path: str
    ffprobe_path: str
    fonts_dir: Path


@dataclass(frozen=True)
class FinalizedClip:
    video_path: Path
    cover_path: Path
    captions: list[list[Word]]
    voice_lufs_before: float
    final_lufs: float


class FinalizingError(Exception):
    pass


def finalize_clip(
    folder: ClipFolder,
    clip_seconds: float,
    tools: ExportTools,
    runner: ToolRunner,
    cover_at_seconds: float | None = None,
    scene_path: Path | None = None,
    music_path: Path | None = None,
    levels: MixLevels | None = None,
) -> FinalizedClip:
    """cover_at_seconds picks the cover's frame; the middle of the clip by default.
    scene_path is the picture (and game sound) the narration goes over; the clip itself by
    default. A Reels take passes its scene without the voice, which is already mixed into
    the clip. music_path is a song under the whole clip; levels balance the voice, the
    scene's sound and the music (the normal levels by default)."""
    scene = folder.clip_path if scene_path is None else scene_path
    music = None if music_path is None else BackgroundMusic(music_path, clip_seconds)
    captions = _timed_captions(folder)
    (folder.path / export_commands.ASS_FILE_NAME).write_text(build_ass(captions), encoding="utf-8")
    voice = parse_measurement(
        runner.run(
            export_commands.measure_leveled_voice(tools.ffmpeg_path, folder.narration_path)
        ).stderr
    )
    has_audio = bool(
        runner.run(export_commands.has_audio_stream(tools.ffprobe_path, scene)).stdout.strip()
    )
    voice_filter = leveling_voice_filter(voice)
    mix = parse_measurement(
        runner.run(
            export_commands.measure_mix(
                tools.ffmpeg_path,
                scene,
                folder.narration_path,
                voice_filter,
                has_audio,
                music,
                levels,
            )
        ).stderr
    )
    video_path = folder.path / FINAL_FILE_NAME
    runner.run(
        export_commands.render_final(
            tools.ffmpeg_path,
            scene,
            folder.narration_path,
            voice_filter,
            normalizing_filter(mix),
            has_audio,
            tools.fonts_dir,
            video_path,
            music,
            levels,
        ),
        cwd=folder.path,
    )
    cover_path = folder.path / COVER_FILE_NAME
    cover_at = clip_seconds / 2 if cover_at_seconds is None else cover_at_seconds
    runner.run(export_commands.extract_frame(tools.ffmpeg_path, scene, cover_at, cover_path))
    final = parse_measurement(
        runner.run(export_commands.measure_loudness(tools.ffmpeg_path, video_path)).stderr
    )
    return FinalizedClip(
        video_path, cover_path, captions, voice.integrated_lufs, final.integrated_lufs
    )


def _timed_captions(folder: ClipFolder) -> list[list[Word]]:
    if not folder.narration_path.is_file():
        raise FinalizingError("Falta a narração: grave e aceite uma com studio.narrate.")
    srt_path = captions_path(folder.path)
    if not srt_path.is_file():
        raise FinalizingError("Falta a legenda: gere com studio.subtitle e revise o legenda.srt.")
    blocks = parse_srt(srt_path.read_text(encoding="utf-8"))
    if not blocks:
        raise FinalizingError(f"{srt_path} não tem nenhum bloco de legenda.")
    heard = load_words(words_path(folder.path)) if words_path(folder.path).is_file() else []
    return [timed_words(block, heard) for block in blocks]
