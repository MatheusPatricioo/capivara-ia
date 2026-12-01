"""Turns a video recorded outside the world into a Reels take, so it goes through the same
edit as a take recorded in Reels mode: captions, review, tightening, posting.

A take is made of parts (see reels_take). Importing writes those parts from her creator's
files:

- the video's picture becomes the silent picture (.video.mp4), fitted to 1080x1920;
- with a separate audio (a voice recorded over a silent video), that audio is the voice
  (.voice.wav) and the video's own sound, if it has any, plays under it (.game.wav);
- without one, the video's own sound is the voice;
- a song, if chosen, plays under it all (.music.wav), and the volume of each sound is
  saved in the clip's folder (mixagem.json).

Every sound is cut or padded to the length of the video, starting at the same instant, so
an audio recorded over the video stays in sync. The files given are only read.

change_sound brings a song into a take already made (or takes it out) and saves new
volumes, from the review screen, before the take is edited again.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import datetime
from pathlib import Path

from studio import export_commands
from studio.clip_folder import ClipFolder
from studio.finalizing import ToolRunner
from studio.mix_levels import MixLevels, load_mix_levels, save_mix_levels
from studio.reels_take import MUSIC_SUFFIX, ReelsTake

TAKE_NAME_FORMAT = "reels-%Y-%m-%d-%H%M%S"
"""The same name the world gives a take recorded in Reels mode."""


class ReelsImportError(Exception):
    """Raised, in Portuguese, when the files cannot become a take."""


@dataclass(frozen=True)
class ImportSources:
    video_path: Path
    voice_path: Path | None = None
    """A voice recorded apart, over the video. None: the video's own sound is the voice."""
    music_path: Path | None = None
    """A song to play under the take, from its start."""


@dataclass(frozen=True)
class MediaTools:
    ffmpeg_path: str
    ffprobe_path: str


def imported_take_path(clips_dir: Path, moment: datetime) -> Path:
    return clips_dir / f"{moment.strftime(TAKE_NAME_FORMAT)}.mp4"


def import_take(
    sources: ImportSources,
    clips_dir: Path,
    moment: datetime,
    tools: MediaTools,
    runner: ToolRunner,
    levels: MixLevels | None = None,
) -> ReelsTake:
    """Writes the take's parts in clips_dir and returns the take, ready to be edited.
    levels, when given, are saved in the take's clip folder for its edit."""
    _check_files_exist(sources)
    take_path = imported_take_path(clips_dir, moment)
    if take_path.exists():
        raise ReelsImportError(f"Já existe um take chamado {take_path.name}: tente de novo.")
    video_has_sound = _has_sound(sources.video_path, tools, runner)
    if sources.voice_path is None and not video_has_sound:
        raise ReelsImportError("O vídeo não tem som: importe também o áudio com a sua voz.")
    seconds = _duration_seconds(sources.video_path, tools, runner)
    keeps_video_sound = sources.voice_path is not None and video_has_sound
    take = ReelsTake.parts_for(
        take_path,
        has_game_audio=keeps_video_sound,
        has_music=sources.music_path is not None,
    )
    clips_dir.mkdir(parents=True, exist_ok=True)
    with _removing_parts_on_failure(take):
        _write_parts(sources, take, seconds, tools.ffmpeg_path, runner)
    if levels is not None:
        save_mix_levels(levels, ClipFolder(take_path, clips_dir).path)
    return take


@dataclass(frozen=True)
class SoundChange:
    """Her creator's changes to the sound of a take already made. None keeps it as it is."""

    music_path: Path | None = None
    """A new song, in place of the take's music (or as its first one)."""
    removes_music: bool = False
    voice_percent: int | None = None
    scene_percent: int | None = None
    music_percent: int | None = None


def change_sound(
    take: ReelsTake,
    folder_path: Path,
    change: SoundChange,
    tools: MediaTools,
    runner: ToolRunner,
) -> ReelsTake:
    """Swaps or removes the take's music and saves new levels in its clip folder, for the
    edit that follows. Returns the take as it is now."""
    if change.music_path is not None:
        take = _replace_music(take, change.music_path, tools, runner)
    elif change.removes_music and take.music_path is not None:
        take.music_path.unlink(missing_ok=True)
        take = replace(take, music_path=None)
    _save_changed_levels(folder_path, change)
    return take


def _replace_music(
    take: ReelsTake, music_path: Path, tools: MediaTools, runner: ToolRunner
) -> ReelsTake:
    if not music_path.is_file():
        raise ReelsImportError(f"Arquivo não encontrado: {music_path}")
    seconds = _duration_seconds(take.video_path, tools, runner)
    take_music_path = take.mixed_path.with_name(take.mixed_path.stem + MUSIC_SUFFIX)
    runner.run(
        export_commands.import_audio(tools.ffmpeg_path, music_path, take_music_path, seconds)
    )
    return replace(take, music_path=take_music_path)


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


def _write_parts(
    sources: ImportSources, take: ReelsTake, seconds: float, ffmpeg_path: str, runner: ToolRunner
) -> None:
    runner.run(export_commands.import_picture(ffmpeg_path, sources.video_path, take.video_path))
    voice_source = sources.video_path if sources.voice_path is None else sources.voice_path
    runner.run(export_commands.import_audio(ffmpeg_path, voice_source, take.voice_path, seconds))
    if take.game_audio_path is not None:
        runner.run(
            export_commands.import_audio(
                ffmpeg_path, sources.video_path, take.game_audio_path, seconds
            )
        )
    if sources.music_path is not None and take.music_path is not None:
        runner.run(
            export_commands.import_audio(ffmpeg_path, sources.music_path, take.music_path, seconds)
        )
    # The take's own MP4, picture and voice, like the one the world saves: the take's name
    # and a quick way to watch it. The edit only reads the parts.
    runner.run(
        export_commands.mux_scene(ffmpeg_path, take.video_path, take.voice_path, take.mixed_path)
    )


def _check_files_exist(sources: ImportSources) -> None:
    for path in [sources.video_path, sources.voice_path, sources.music_path]:
        if path is not None and not path.is_file():
            raise ReelsImportError(f"Arquivo não encontrado: {path}")


def _has_sound(video_path: Path, tools: MediaTools, runner: ToolRunner) -> bool:
    output = runner.run(export_commands.has_audio_stream(tools.ffprobe_path, video_path))
    return bool(output.stdout.strip())


def _duration_seconds(video_path: Path, tools: MediaTools, runner: ToolRunner) -> float:
    output = runner.run(export_commands.probe_duration(tools.ffprobe_path, video_path))
    try:
        return float(output.stdout.strip())
    except ValueError as error:
        raise ReelsImportError(
            f"Não consegui ler a duração de {video_path.name}: é mesmo um vídeo?"
        ) from error


@contextmanager
def _removing_parts_on_failure(take: ReelsTake) -> Iterator[None]:
    """A take left half written would look like a real one: on any failure, its parts go."""
    try:
        yield
    except BaseException:
        parts = [take.mixed_path, take.video_path, take.voice_path]
        for path in [*parts, take.game_audio_path, take.music_path]:
            if path is not None:
                path.unlink(missing_ok=True)
        raise
