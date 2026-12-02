"""Turns a video recorded outside the world into a Reels take, so it goes through the same
edit as a take recorded in Reels mode: captions, review, tightening, posting.

The video can be several videos joined one after the other (a narration longer than the
first video goes on over the next), and each one can be cut to only a piece of it (from,
to). Below, "the video" means those pieces joined.

A take is made of parts (see reels_take). Importing writes those parts from her creator's
files:

- the video's picture becomes the silent picture (.video.mp4), fitted to 1080x1920;
- with a separate audio (a voice recorded over a silent video), that audio is the voice
  (.voice.wav) and the video's own sound, if it has any, plays under it (.game.wav);
- without one, the video's own sound is the voice;
- a song, if chosen, plays under it all (.music.wav), and the volume of each sound is
  saved in the clip's folder (mixagem.json).

Every sound is cut or padded to the length of the take, starting at the same instant, so
an audio recorded over the video stays in sync. A piece without sound is silence over its
own length, so the pieces after it stay in sync too. A separate narration longer than the
video is never cut: the take lasts as long as it, and the video's last frame holds still
until it ends (plan_import tells how many seconds of video are missing, to join more).
The files given are only read.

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
from studio.export_commands import VideoCut
from studio.finalizing import ToolRunner
from studio.mix_levels import MixLevels, load_mix_levels, save_mix_levels
from studio.reels_take import MUSIC_SUFFIX, ReelsTake

# ffprobe rounds a duration: a piece may end a few milliseconds after it.
DURATION_TOLERANCE_SECONDS = 0.05

TAKE_NAME_FORMAT = "reels-%Y-%m-%d-%H%M%S"
"""The same name the world gives a take recorded in Reels mode."""


class ReelsImportError(Exception):
    """Raised, in Portuguese, when the files cannot become a take."""


@dataclass(frozen=True)
class MediaPiece:
    """A video or a recorded narration and the piece of it that goes into the take. None:
    from its start, or to its end."""

    path: Path
    start_seconds: float | None = None
    end_seconds: float | None = None

    def __post_init__(self) -> None:
        start = 0.0 if self.start_seconds is None else self.start_seconds
        _check_not_negative(start, self.path)
        if self.end_seconds is not None and self.end_seconds <= start:
            raise ReelsImportError(
                f"O trecho de {self.path.name} termina em {_seconds(self.end_seconds)}, "
                f"antes de começar ({_seconds(start)})."
            )


@dataclass(frozen=True)
class ImportSources:
    videos: tuple[MediaPiece, ...]
    """The pieces, in the order they play. At least one."""
    voices: tuple[MediaPiece, ...] = ()
    """The narration recorded apart (in one go or bit by bit), its pieces one after the
    other from the take's start, over the video. None: the video's own sound is the voice."""
    music_path: Path | None = None
    """A song to play under the take."""
    music_start_seconds: float = 0.0
    """Where in the song the take's music starts (its chorus, say)."""
    music_end_seconds: float | None = None
    """Where in the song it stops (fading out). None: it plays on to the take's end."""
    music_delay_seconds: float = 0.0
    """How far into the take the music comes in."""


@dataclass(frozen=True)
class ImportPlan:
    """The import measured before anything is written: how long each piece is and how much
    video the narration still needs."""

    cuts: tuple[VideoCut, ...]
    narration_seconds: float | None
    """The separate narration's length. None: the video's own sound is the narration."""
    music_seconds: float | None = None
    """The whole song's length, None without music."""
    voice_cuts: tuple[VideoCut, ...] = ()
    """The narration's pieces, measured (read the way a video's sound is)."""

    @property
    def video_seconds(self) -> float:
        return sum(cut.seconds for cut in self.cuts)

    @property
    def seconds(self) -> float:
        """The take's length: the video's, or the narration's when it is longer."""
        return max(self.video_seconds, self.narration_seconds or 0.0)

    @property
    def missing_video_seconds(self) -> float:
        """How long the last frame holds still at the end, while the narration goes on."""
        return self.seconds - self.video_seconds

    @property
    def video_has_sound(self) -> bool:
        return any(cut.has_sound for cut in self.cuts)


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
    take_path = imported_take_path(clips_dir, moment)
    if take_path.exists():
        raise ReelsImportError(f"Já existe um take chamado {take_path.name}: tente de novo.")
    plan = plan_import(sources, tools, runner)
    if not sources.voices and not plan.video_has_sound:
        raise ReelsImportError("O vídeo não tem som: importe também o áudio com a sua voz.")
    keeps_video_sound = bool(sources.voices) and plan.video_has_sound
    take = ReelsTake.parts_for(
        take_path,
        has_game_audio=keeps_video_sound,
        has_music=sources.music_path is not None,
    )
    clips_dir.mkdir(parents=True, exist_ok=True)
    with _removing_parts_on_failure(take):
        _write_parts(sources, plan, take, tools.ffmpeg_path, runner)
    if levels is not None:
        save_mix_levels(levels, ClipFolder(take_path, clips_dir).path)
    return take


def plan_import(sources: ImportSources, tools: MediaTools, runner: ToolRunner) -> ImportPlan:
    """Measures the files (ffprobe only, nothing is written): the length of each piece and
    of the narration. Raises ReelsImportError for a missing file or a piece out of its video."""
    _check_files_exist(sources)
    cuts = tuple(_cut_of(piece, tools, runner) for piece in sources.videos)
    voice_cuts = tuple(_cut_of(piece, tools, runner) for piece in sources.voices)
    narration_seconds = sum(cut.seconds for cut in voice_cuts) if voice_cuts else None
    music_seconds = (
        None if sources.music_path is None else duration_seconds(sources.music_path, tools, runner)
    )
    plan = ImportPlan(cuts, narration_seconds, music_seconds, voice_cuts)
    if music_seconds is not None:
        _check_music_piece(sources, music_seconds, plan.seconds)
    return plan


def _check_music_piece(sources: ImportSources, music_seconds: float, take_seconds: float) -> None:
    start = sources.music_start_seconds
    if start >= music_seconds:
        raise ReelsImportError(
            f"A música tem {_seconds(music_seconds)}, mas começaria em {_seconds(start)}."
        )
    end = sources.music_end_seconds
    if end is not None and end <= start:
        raise ReelsImportError(
            f"A música terminaria em {_seconds(end)}, antes de começar ({_seconds(start)})."
        )
    if sources.music_delay_seconds >= take_seconds:
        raise ReelsImportError(
            f"O vídeo tem {_seconds(take_seconds)}, "
            f"mas a música entraria em {_seconds(sources.music_delay_seconds)}."
        )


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
    seconds = duration_seconds(take.video_path, tools, runner)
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


def _cut_of(piece: MediaPiece, tools: MediaTools, runner: ToolRunner) -> VideoCut:
    """The piece measured against its file: where it starts and how long it lasts."""
    duration = duration_seconds(piece.path, tools, runner)
    start = 0.0 if piece.start_seconds is None else piece.start_seconds
    end = duration if piece.end_seconds is None else piece.end_seconds
    if end > duration + DURATION_TOLERANCE_SECONDS:
        raise ReelsImportError(
            f"{piece.path.name} tem {_seconds(duration)}, mas o trecho vai até {_seconds(end)}."
        )
    if start >= duration:
        raise ReelsImportError(
            f"{piece.path.name} tem {_seconds(duration)}, mas o trecho começa em {_seconds(start)}."
        )
    has_sound = _has_sound(piece.path, tools, runner)
    return VideoCut(piece.path, start, min(end, duration) - start, has_sound)


def _write_parts(
    sources: ImportSources,
    plan: ImportPlan,
    take: ReelsTake,
    ffmpeg_path: str,
    runner: ToolRunner,
) -> None:
    seconds = plan.seconds
    cuts = list(plan.cuts)
    runner.run(
        export_commands.import_picture(
            ffmpeg_path, cuts, take.video_path, plan.missing_video_seconds
        )
    )
    # The narration: the video's own sound, or the recorded pieces one after the other.
    voice_cuts = list(plan.voice_cuts) if plan.voice_cuts else cuts
    runner.run(
        export_commands.import_videos_sound(ffmpeg_path, voice_cuts, take.voice_path, seconds)
    )
    if take.game_audio_path is not None:
        runner.run(
            export_commands.import_videos_sound(ffmpeg_path, cuts, take.game_audio_path, seconds)
        )
    if sources.music_path is not None and take.music_path is not None:
        runner.run(_music_command(sources, plan, ffmpeg_path, take.music_path))
    # The take's own MP4, picture and voice, like the one the world saves: the take's name
    # and a quick way to watch it. The edit only reads the parts.
    runner.run(
        export_commands.mux_scene(ffmpeg_path, take.video_path, take.voice_path, take.mixed_path)
    )


def _music_command(
    sources: ImportSources, plan: ImportPlan, ffmpeg_path: str, output_path: Path
) -> list[str]:
    """The whole rest of the song from its start, or, when it is cut or comes in later, just
    its piece."""
    assert sources.music_path is not None
    is_whole = sources.music_end_seconds is None and sources.music_delay_seconds == 0.0
    if is_whole:
        return export_commands.import_audio(
            ffmpeg_path, sources.music_path, output_path, plan.seconds, sources.music_start_seconds
        )
    song_end = plan.music_seconds if plan.music_seconds is not None else plan.seconds
    end = sources.music_end_seconds if sources.music_end_seconds is not None else song_end
    piece = export_commands.MusicPiece(
        sources.music_start_seconds, min(end, song_end), sources.music_delay_seconds
    )
    return export_commands.import_music_piece(
        ffmpeg_path, sources.music_path, output_path, plan.seconds, piece
    )


def _check_files_exist(sources: ImportSources) -> None:
    if not sources.videos:
        raise ReelsImportError("Escolha pelo menos um vídeo.")
    piece_paths = [piece.path for piece in (*sources.videos, *sources.voices)]
    for path in [*piece_paths, sources.music_path]:
        if path is not None and not path.is_file():
            raise ReelsImportError(f"Arquivo não encontrado: {path}")


def _has_sound(video_path: Path, tools: MediaTools, runner: ToolRunner) -> bool:
    output = runner.run(export_commands.has_audio_stream(tools.ffprobe_path, video_path))
    return bool(output.stdout.strip())


def duration_seconds(video_path: Path, tools: MediaTools, runner: ToolRunner) -> float:
    output = runner.run(export_commands.probe_duration(tools.ffprobe_path, video_path))
    try:
        return float(output.stdout.strip())
    except ValueError as error:
        raise ReelsImportError(
            f"Não consegui ler a duração de {video_path.name}: é mesmo um vídeo?"
        ) from error


def _check_not_negative(start_seconds: float, path: Path) -> None:
    if start_seconds < 0:
        raise ReelsImportError(f"O trecho de {path.name} começa antes do 0 s.")


def _seconds(seconds: float) -> str:
    """'8 s', '12,5 s': how a time reads in a message."""
    return f"{seconds:g}".replace(".", ",") + " s"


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
