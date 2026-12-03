from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

import pytest

from studio.clip_folder import ClipFolder
from studio.export_commands import MusicPiece
from studio.finalizing import ToolOutput
from studio.mix_levels import MixLevels, load_mix_levels
from studio.reels_importing import (
    ImportPlan,
    ImportSources,
    MediaPiece,
    MediaTools,
    ReelsImportError,
    import_take,
    plan_import,
)
from studio.reels_take import ReelsTake
from studio.take_music import full_music_path, load_music_cut
from studio.take_sound import MusicCut, SoundChange, change_sound

VIDEO_SECONDS = "8.0\n"
MOMENT = datetime(2026, 12, 1, 10, 15, 0)


class FakeRunner:
    """Answers like ffprobe (every video lasts 8 s and has sound unless told otherwise) and
    like ffmpeg, writing a small file wherever a command writes one."""

    def __init__(
        self,
        video_has_sound: bool = True,
        duration: str = VIDEO_SECONDS,
        silent_video_names: tuple[str, ...] = (),
        duration_by_name: dict[str, str] | None = None,
    ) -> None:
        self.calls: list[list[str]] = []
        self._video_has_sound = video_has_sound
        self._duration = duration
        self._silent_video_names = silent_video_names
        self._duration_by_name = duration_by_name or {}

    def run(self, arguments: list[str], cwd: Path | None = None) -> ToolOutput:
        self.calls.append(arguments)
        if "format=duration" in arguments:
            name = Path(arguments[-1]).name
            return ToolOutput(self._duration_by_name.get(name, self._duration), "")
        if arguments[0] == "ffprobe":
            has_sound = self._video_has_sound and Path(arguments[-1]).name not in (
                self._silent_video_names
            )
            return ToolOutput("1\n" if has_sound else "", "")
        Path(arguments[-1]).write_bytes(b"part")
        return ToolOutput("", "")

    def command_writing(self, path: Path | None) -> list[str]:
        return next(call for call in self.calls if call[-1] == str(path))


class BrokenRunner(FakeRunner):
    """ffmpeg breaks while writing the voice, after the picture is already written."""

    def run(self, arguments: list[str], cwd: Path | None = None) -> ToolOutput:
        if arguments[-1].endswith(".voice.wav"):
            raise RuntimeError("ffmpeg failed")
        return super().run(arguments, cwd)


@dataclass
class Importer:
    """Her creator's files and the clips folder the take goes to."""

    video_path: Path
    voice_path: Path
    music_path: Path
    clips_dir: Path
    second_video_path: Path

    def run(
        self,
        runner: FakeRunner,
        with_voice: bool = True,
        with_music: bool = False,
        levels: MixLevels | None = None,
        pieces: tuple[MediaPiece, ...] | None = None,
    ) -> ReelsTake:
        sources = ImportSources(
            pieces or (MediaPiece(self.video_path),),
            (MediaPiece(self.voice_path),) if with_voice else (),
            self.music_path if with_music else None,
        )
        tools = MediaTools("ffmpeg", "ffprobe")
        return import_take(sources, self.clips_dir, MOMENT, tools, runner, levels)


@pytest.fixture
def importer(tmp_path: Path) -> Importer:
    recordings = tmp_path / "gravacoes"
    recordings.mkdir()
    video_path = recordings / "passeio.mov"
    voice_path = recordings / "voz.m4a"
    music_path = recordings / "trilha.mp3"
    second_video_path = recordings / "pastas.mp4"
    for path in [video_path, voice_path, music_path, second_video_path]:
        path.write_bytes(b"recording")
    return Importer(video_path, voice_path, music_path, tmp_path / "clipes", second_video_path)


def test_the_take_is_named_like_one_recorded_in_the_world(importer: Importer) -> None:
    take = importer.run(FakeRunner())

    assert take.mixed_path == importer.clips_dir / "reels-2026-12-01-101500.mp4"


def test_the_picture_of_the_video_becomes_the_silent_picture(importer: Importer) -> None:
    runner = FakeRunner()

    take = importer.run(runner)

    assert str(importer.video_path) in runner.command_writing(take.video_path)


def test_the_separate_audio_becomes_the_voice(importer: Importer) -> None:
    runner = FakeRunner()

    take = importer.run(runner)

    assert str(importer.voice_path) in runner.command_writing(take.voice_path)


def test_the_sound_of_the_video_plays_under_the_separate_voice(importer: Importer) -> None:
    runner = FakeRunner()

    take = importer.run(runner)

    assert str(importer.video_path) in runner.command_writing(take.game_audio_path)


def test_a_silent_video_with_a_separate_voice_has_no_sound_under_it(importer: Importer) -> None:
    take = importer.run(FakeRunner(video_has_sound=False))

    assert take.game_audio_path is None


def test_without_a_separate_audio_the_sound_of_the_video_is_the_voice(importer: Importer) -> None:
    runner = FakeRunner()

    take = importer.run(runner, with_voice=False)

    assert str(importer.video_path) in runner.command_writing(take.voice_path)


def test_without_a_separate_audio_nothing_plays_under_the_voice(importer: Importer) -> None:
    take = importer.run(FakeRunner(), with_voice=False)

    assert take.game_audio_path is None


def test_a_silent_video_needs_a_separate_audio(importer: Importer) -> None:
    with pytest.raises(ReelsImportError, match="não tem som"):
        importer.run(FakeRunner(video_has_sound=False), with_voice=False)


def test_the_voice_lasts_exactly_as_long_as_the_video(importer: Importer) -> None:
    runner = FakeRunner()

    take = importer.run(runner)

    assert "-t 8.000" in " ".join(runner.command_writing(take.voice_path))


def test_the_imported_take_can_be_edited_like_any_take(importer: Importer) -> None:
    take = importer.run(FakeRunner())

    assert ReelsTake.from_mixed(take.mixed_path) == take


def test_without_a_song_the_take_has_no_music(importer: Importer) -> None:
    assert importer.run(FakeRunner()).music_path is None


def test_the_chosen_song_becomes_the_music_of_the_take(importer: Importer) -> None:
    runner = FakeRunner()

    take = importer.run(runner, with_music=True)

    assert str(importer.music_path) in runner.command_writing(take.music_path)


def test_the_chosen_levels_are_saved_for_the_edit(importer: Importer) -> None:
    take = importer.run(FakeRunner(), levels=MixLevels(80, 30, 25))

    folder = ClipFolder(take.mixed_path, importer.clips_dir)
    assert load_mix_levels(folder.path) == MixLevels(80, 30, 25)


def test_a_missing_file_is_reported(importer: Importer) -> None:
    importer.voice_path.unlink()

    with pytest.raises(ReelsImportError, match="voz.m4a"):
        importer.run(FakeRunner())


def test_never_overwrites_a_take_with_the_same_name(importer: Importer) -> None:
    importer.run(FakeRunner())

    with pytest.raises(ReelsImportError, match="Já existe"):
        importer.run(FakeRunner())


def test_a_file_without_a_duration_is_reported(importer: Importer) -> None:
    with pytest.raises(ReelsImportError, match="passeio.mov"):
        importer.run(FakeRunner(duration="N/A\n"))


def test_a_failed_import_leaves_no_half_written_take(importer: Importer) -> None:
    with pytest.raises(RuntimeError):
        importer.run(BrokenRunner())

    assert list(importer.clips_dir.iterdir()) == []


@pytest.fixture
def joined_pieces(importer: Importer) -> tuple[MediaPiece, ...]:
    """The whole first video (8 s) and the piece from 2 s to 5 s of the second one."""
    return (
        MediaPiece(importer.video_path),
        MediaPiece(importer.second_video_path, start_seconds=2.0, end_seconds=5.0),
    )


def test_joined_videos_all_go_into_the_picture(
    importer: Importer, joined_pieces: tuple[MediaPiece, ...]
) -> None:
    runner = FakeRunner()

    take = importer.run(runner, pieces=joined_pieces)

    picture_command = runner.command_writing(take.video_path)
    assert str(importer.video_path) in picture_command
    assert str(importer.second_video_path) in picture_command


def test_the_voice_lasts_as_long_as_the_joined_pieces(
    importer: Importer, joined_pieces: tuple[MediaPiece, ...]
) -> None:
    runner = FakeRunner()

    take = importer.run(runner, pieces=joined_pieces)

    assert "-t 11.000" in " ".join(runner.command_writing(take.voice_path))


def test_without_a_separate_audio_the_joined_videos_sound_is_the_voice(
    importer: Importer, joined_pieces: tuple[MediaPiece, ...]
) -> None:
    runner = FakeRunner()

    take = importer.run(runner, with_voice=False, pieces=joined_pieces)

    assert str(importer.second_video_path) in runner.command_writing(take.voice_path)


def test_one_silent_piece_does_not_stop_the_other_from_being_the_voice(
    importer: Importer, joined_pieces: tuple[MediaPiece, ...]
) -> None:
    runner = FakeRunner(silent_video_names=("pastas.mp4",))

    take = importer.run(runner, with_voice=False, pieces=joined_pieces)

    assert "anullsrc" in " ".join(runner.command_writing(take.voice_path))


def test_a_piece_that_ends_after_its_video_is_reported(importer: Importer) -> None:
    piece = MediaPiece(importer.video_path, end_seconds=20.0)

    with pytest.raises(ReelsImportError, match="passeio.mov tem 8 s"):
        importer.run(FakeRunner(), pieces=(piece,))


def test_a_piece_that_starts_after_its_video_is_reported(importer: Importer) -> None:
    piece = MediaPiece(importer.video_path, start_seconds=9.0)

    with pytest.raises(ReelsImportError, match="começa em 9 s"):
        importer.run(FakeRunner(), pieces=(piece,))


def test_a_piece_that_ends_before_it_starts_is_reported(importer: Importer) -> None:
    with pytest.raises(ReelsImportError, match="antes de começar"):
        MediaPiece(importer.video_path, start_seconds=5.0, end_seconds=3.0)


def test_importing_without_videos_is_reported(importer: Importer) -> None:
    sources = ImportSources(())
    tools = MediaTools("ffmpeg", "ffprobe")

    with pytest.raises(ReelsImportError, match="pelo menos um vídeo"):
        import_take(sources, importer.clips_dir, MOMENT, tools, FakeRunner())


LONG_NARRATION = {"voz.m4a": "12.0\n"}


def plan_of(importer: Importer, runner: FakeRunner, with_voice: bool = True) -> ImportPlan:
    sources = ImportSources(
        (MediaPiece(importer.video_path),), (MediaPiece(importer.voice_path),) if with_voice else ()
    )
    return plan_import(sources, MediaTools("ffmpeg", "ffprobe"), runner)


def test_the_plan_tells_how_much_video_the_narration_still_needs(importer: Importer) -> None:
    plan = plan_of(importer, FakeRunner(duration_by_name=LONG_NARRATION))

    assert plan.missing_video_seconds == 4.0


def test_a_shorter_narration_needs_no_more_video(importer: Importer) -> None:
    plan = plan_of(importer, FakeRunner(duration_by_name={"voz.m4a": "5.0\n"}))

    assert plan.missing_video_seconds == 0.0


def test_without_a_separate_narration_the_plan_has_no_narration_length(
    importer: Importer,
) -> None:
    plan = plan_of(importer, FakeRunner(), with_voice=False)

    assert plan.narration_seconds is None


def test_a_longer_narration_is_never_cut(importer: Importer) -> None:
    runner = FakeRunner(duration_by_name=LONG_NARRATION)

    take = importer.run(runner)

    assert "-t 12.000" in " ".join(runner.command_writing(take.voice_path))


def test_the_last_frame_holds_still_while_a_longer_narration_goes_on(
    importer: Importer,
) -> None:
    runner = FakeRunner(duration_by_name=LONG_NARRATION)

    take = importer.run(runner)

    assert "stop_duration=4.000" in " ".join(runner.command_writing(take.video_path))


@pytest.fixture
def made_take(importer: Importer) -> ReelsTake:
    """A take already imported, with a song and the normal levels."""
    return importer.run(FakeRunner(), with_music=True, levels=MixLevels())


def music_of(take: ReelsTake) -> Path:
    """The music of a take made with a song, which is never missing."""
    assert take.music_path is not None
    return take.music_path


def change(
    importer: Importer, take: ReelsTake, sound: SoundChange, runner: FakeRunner | None = None
) -> ReelsTake:
    folder = ClipFolder(take.mixed_path, importer.clips_dir)
    tools = MediaTools("ffmpeg", "ffprobe")
    return change_sound(take, folder.path, sound, tools, runner or FakeRunner())


def test_a_new_song_replaces_the_music_of_the_take(
    importer: Importer, made_take: ReelsTake
) -> None:
    other_song = importer.video_path.with_name("outra.mp3")
    other_song.write_bytes(b"song")
    runner = FakeRunner()

    change(importer, made_take, SoundChange(music_path=other_song), runner)

    assert str(other_song) in runner.command_writing(full_music_path(made_take))


def test_removing_the_music_deletes_its_part(importer: Importer, made_take: ReelsTake) -> None:
    change(importer, made_take, SoundChange(removes_music=True))

    assert ReelsTake.from_mixed(made_take.mixed_path).music_path is None


def test_a_take_without_music_gets_its_first_song(importer: Importer) -> None:
    take = importer.run(FakeRunner())

    changed = change(importer, take, SoundChange(music_path=importer.music_path))

    assert changed.music_path == take.mixed_path.with_name("reels-2026-12-01-101500.music.wav")


def test_a_changed_level_keeps_the_others_saved(importer: Importer, made_take: ReelsTake) -> None:
    change(importer, made_take, SoundChange(music_percent=0))

    folder = ClipFolder(made_take.mixed_path, importer.clips_dir)
    assert load_mix_levels(folder.path) == MixLevels(100, 100, 0)


def test_no_change_leaves_the_take_as_it_is(importer: Importer, made_take: ReelsTake) -> None:
    assert change(importer, made_take, SoundChange()) == made_take


def test_a_missing_new_song_is_reported(importer: Importer, made_take: ReelsTake) -> None:
    with pytest.raises(ReelsImportError, match="sumiu.mp3"):
        change(importer, made_take, SoundChange(music_path=importer.clips_dir / "sumiu.mp3"))


def music_sources(importer: Importer, music_start_seconds: float) -> ImportSources:
    return ImportSources(
        (MediaPiece(importer.video_path),),
        (MediaPiece(importer.voice_path),),
        importer.music_path,
        music_start_seconds,
    )


def test_the_music_starts_from_the_chosen_point_of_the_song(importer: Importer) -> None:
    runner = FakeRunner(duration_by_name={"trilha.mp3": "180.0\n"})
    sources = music_sources(importer, 30.0)

    take = import_take(sources, importer.clips_dir, MOMENT, MediaTools("ffmpeg", "ffprobe"), runner)

    assert "-ss 30.000" in " ".join(runner.command_writing(take.music_path))


def test_the_plan_knows_the_whole_song_length(importer: Importer) -> None:
    runner = FakeRunner(duration_by_name={"trilha.mp3": "180.0\n"})

    plan = plan_import(music_sources(importer, 0.0), MediaTools("ffmpeg", "ffprobe"), runner)

    assert plan.music_seconds == 180.0


def test_a_music_start_after_the_song_ends_is_reported(importer: Importer) -> None:
    runner = FakeRunner(duration_by_name={"trilha.mp3": "180.0\n"})

    with pytest.raises(ReelsImportError, match="começaria em 200 s"):
        plan_import(music_sources(importer, 200.0), MediaTools("ffmpeg", "ffprobe"), runner)


def cut_music_sources(
    importer: Importer, end_seconds: float | None, delay_seconds: float
) -> ImportSources:
    return ImportSources(
        (MediaPiece(importer.video_path),),
        (MediaPiece(importer.voice_path),),
        importer.music_path,
        30.0,
        end_seconds,
        delay_seconds,
    )


def test_a_music_cut_before_its_end_plays_only_its_piece(importer: Importer) -> None:
    runner = FakeRunner(duration_by_name={"trilha.mp3": "180.0\n"})
    sources = cut_music_sources(importer, 34.0, 0.0)

    take = import_take(sources, importer.clips_dir, MOMENT, MediaTools("ffmpeg", "ffprobe"), runner)

    assert "-ss 30.000 -t 4.000" in " ".join(runner.command_writing(take.music_path))


def test_a_music_that_comes_in_later_is_delayed(importer: Importer) -> None:
    runner = FakeRunner(duration_by_name={"trilha.mp3": "180.0\n"})
    sources = cut_music_sources(importer, None, 1.5)

    take = import_take(sources, importer.clips_dir, MOMENT, MediaTools("ffmpeg", "ffprobe"), runner)

    assert "adelay=1500" in " ".join(runner.command_writing(take.music_path))


def test_a_music_starting_before_the_song_is_reported(importer: Importer) -> None:
    runner = FakeRunner(duration_by_name={"trilha.mp3": "180.0\n"})

    with pytest.raises(ReelsImportError, match="começaria antes do 0 s"):
        plan_import(music_sources(importer, -5.0), MediaTools("ffmpeg", "ffprobe"), runner)


def test_a_music_coming_in_before_the_video_is_reported(importer: Importer) -> None:
    runner = FakeRunner(duration_by_name={"trilha.mp3": "180.0\n"})

    with pytest.raises(ReelsImportError, match="entraria antes do 0 s"):
        plan_import(
            cut_music_sources(importer, None, -2.0), MediaTools("ffmpeg", "ffprobe"), runner
        )


def test_an_imported_song_is_kept_whole_next_to_the_take(importer: Importer) -> None:
    runner = FakeRunner(duration_by_name={"trilha.mp3": "180.0\n"})
    sources = cut_music_sources(importer, 34.0, 1.5)

    take = import_take(sources, importer.clips_dir, MOMENT, MediaTools("ffmpeg", "ffprobe"), runner)

    command = " ".join(runner.command_writing(full_music_path(take)))
    assert f"-i {importer.music_path}" in command


def test_the_imported_piece_of_the_song_is_saved_for_the_review(importer: Importer) -> None:
    runner = FakeRunner(duration_by_name={"trilha.mp3": "180.0\n"})
    sources = cut_music_sources(importer, 34.0, 1.5)

    take = import_take(sources, importer.clips_dir, MOMENT, MediaTools("ffmpeg", "ffprobe"), runner)

    folder = ClipFolder(take.mixed_path, importer.clips_dir)
    assert load_music_cut(folder.path) == MusicPiece(30.0, 34.0, 1.5)


def test_a_song_imported_uncut_is_saved_to_its_end(importer: Importer) -> None:
    take = importer.run(FakeRunner(duration_by_name={"trilha.mp3": "180.0\n"}), with_music=True)

    folder = ClipFolder(take.mixed_path, importer.clips_dir)
    assert load_music_cut(folder.path) == MusicPiece(0.0, 180.0, 0.0)


def test_a_take_without_music_saves_no_piece_of_song(importer: Importer) -> None:
    take = importer.run(FakeRunner())

    assert load_music_cut(ClipFolder(take.mixed_path, importer.clips_dir).path) is None


def test_a_music_ending_before_it_starts_is_reported(importer: Importer) -> None:
    runner = FakeRunner(duration_by_name={"trilha.mp3": "180.0\n"})

    with pytest.raises(ReelsImportError, match="antes de começar"):
        plan_import(cut_music_sources(importer, 20.0, 0.0), MediaTools("ffmpeg", "ffprobe"), runner)


def test_a_music_coming_in_after_the_take_ends_is_reported(importer: Importer) -> None:
    runner = FakeRunner(duration_by_name={"trilha.mp3": "180.0\n"})

    with pytest.raises(ReelsImportError, match="a música entraria em"):
        plan_import(
            cut_music_sources(importer, None, 999.0), MediaTools("ffmpeg", "ffprobe"), runner
        )


@pytest.fixture
def second_voice_path(importer: Importer) -> Path:
    path = importer.voice_path.with_name("voz2.m4a")
    path.write_bytes(b"recording")
    return path


@pytest.fixture
def narrated_in_two_goes(importer: Importer, second_voice_path: Path) -> ImportSources:
    return ImportSources(
        (MediaPiece(importer.video_path),),
        (MediaPiece(importer.voice_path, end_seconds=5.0), MediaPiece(second_voice_path)),
    )


def test_a_narration_recorded_bit_by_bit_is_joined_in_order(
    importer: Importer, narrated_in_two_goes: ImportSources, second_voice_path: Path
) -> None:
    runner = FakeRunner()

    take = import_take(
        narrated_in_two_goes, importer.clips_dir, MOMENT, MediaTools("ffmpeg", "ffprobe"), runner
    )

    command = " ".join(runner.command_writing(take.voice_path))
    assert command.index(str(importer.voice_path)) < command.index(str(second_voice_path))


def test_the_narration_lasts_as_long_as_its_pieces_together(
    narrated_in_two_goes: ImportSources,
) -> None:
    runner = FakeRunner(duration_by_name={"voz2.m4a": "6.0\n"})

    plan = plan_import(narrated_in_two_goes, MediaTools("ffmpeg", "ffprobe"), runner)

    assert plan.narration_seconds == 11.0


def test_a_missing_narration_piece_is_reported(
    narrated_in_two_goes: ImportSources, second_voice_path: Path
) -> None:
    second_voice_path.unlink()

    with pytest.raises(ReelsImportError, match="voz2.m4a"):
        plan_import(narrated_in_two_goes, MediaTools("ffmpeg", "ffprobe"), FakeRunner())


# The takes here last 8 s (VIDEO_SECONDS) and so does every song FakeRunner measures.
MUSIC_CUT = MusicCut(start_seconds=2.0, end_seconds=6.0, delay_seconds=1.0)


def test_a_cut_plays_only_its_piece_of_the_whole_song(
    importer: Importer, made_take: ReelsTake
) -> None:
    runner = FakeRunner()

    change(importer, made_take, SoundChange(music_cut=MUSIC_CUT), runner)

    command = " ".join(runner.command_writing(made_take.music_path))
    assert f"-ss 2.000 -t 4.000 -i {full_music_path(made_take)}" in command


def test_the_first_cut_of_an_older_take_keeps_its_music_as_the_whole_song(
    importer: Importer, made_take: ReelsTake
) -> None:
    full_music_path(made_take).unlink()  # made before the whole song was kept
    music_of(made_take).write_bytes(b"music")

    change(importer, made_take, SoundChange(music_cut=MUSIC_CUT))

    assert full_music_path(made_take).read_bytes() == b"music"


def test_the_cut_is_saved_for_the_review_screen(importer: Importer, made_take: ReelsTake) -> None:
    music_of(made_take).write_bytes(b"music")

    change(importer, made_take, SoundChange(music_cut=MUSIC_CUT))

    folder = ClipFolder(made_take.mixed_path, importer.clips_dir)
    assert load_music_cut(folder.path) == MusicPiece(2.0, 6.0, 1.0)


def test_a_new_song_is_kept_whole_next_to_the_take(
    importer: Importer, made_take: ReelsTake
) -> None:
    runner = FakeRunner()

    change(importer, made_take, SoundChange(music_path=importer.music_path), runner)

    assert runner.command_writing(full_music_path(made_take))


def test_cutting_a_take_without_music_is_reported(importer: Importer) -> None:
    take = importer.run(FakeRunner())

    with pytest.raises(ReelsImportError, match="não tem música"):
        change(importer, take, SoundChange(music_cut=MUSIC_CUT))


def test_a_cut_starting_after_the_song_ends_is_reported(
    importer: Importer, made_take: ReelsTake
) -> None:
    music_of(made_take).write_bytes(b"music")

    with pytest.raises(ReelsImportError, match="começaria em 9.0 s"):
        change(importer, made_take, SoundChange(music_cut=MusicCut(start_seconds=9.0)))


def test_removing_the_music_forgets_the_whole_song_and_its_cut(
    importer: Importer, made_take: ReelsTake
) -> None:
    music_of(made_take).write_bytes(b"music")
    change(importer, made_take, SoundChange(music_cut=MUSIC_CUT))

    change(importer, made_take, SoundChange(removes_music=True))

    folder = ClipFolder(made_take.mixed_path, importer.clips_dir)
    assert (full_music_path(made_take).exists(), load_music_cut(folder.path)) == (False, None)
