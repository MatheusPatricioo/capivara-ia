from dataclasses import dataclass
from pathlib import Path

import pytest
from PIL import Image

from studio.captions import CaptionBlock, Word, format_srt
from studio.clip_folder import ClipFolder
from studio.finalizing import ExportTools, ToolOutput
from studio.mix_levels import MixLevels, save_mix_levels
from studio.reels_editing import EditedReels, edit_reels_take
from studio.reels_take import ReelsTake

CLIP_SECONDS = 8.0
VOICE_BYTES = b"RIFF voice of the take"


def measurement(integrated_lufs: float) -> str:
    return (
        f'{{"input_i": "{integrated_lufs}", "input_tp": "-3.0", "input_lra": "4.0",'
        ' "input_thresh": "-27.0", "target_offset": "0.0"}'
    )


class FakeRunner:
    """Answers like ffmpeg and ffprobe: every loudness measurement is -14 LUFS, the scene
    has a sound stream, and every image asked for is a black PNG (no caption found)."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def run(self, arguments: list[str], cwd: Path | None = None) -> ToolOutput:
        self.calls.append(arguments)
        if arguments[0] == "ffprobe":
            return ToolOutput("1\n", "")
        if "null" in arguments:
            return ToolOutput("", measurement(-14.0))
        if arguments[-1].endswith(".png"):
            Image.new("RGB", (8, 8)).save(arguments[-1])
        return ToolOutput("", "")

    def command_writing(self, file_name: str) -> list[str]:
        return next(call for call in self.calls if call[-1].endswith(file_name))


class FakeTranscriber:
    def __init__(self) -> None:
        self.heard: list[Path] = []

    def transcribe(self, audio_path: Path) -> list[Word]:
        self.heard.append(audio_path)
        return [Word("olha", 0.0, 0.4), Word("só", 0.5, 0.9)]


@dataclass
class Studio:
    """A Reels take with all its parts, its clip folder and fake tools to edit it."""

    take: ReelsTake
    folder: ClipFolder
    runner: FakeRunner
    transcriber: FakeTranscriber
    tools: ExportTools

    def edit(self, take: ReelsTake | None = None, redo_captions: bool = False) -> EditedReels:
        return edit_reels_take(
            self.take if take is None else take,
            self.folder,
            CLIP_SECONDS,
            lambda: self.transcriber,
            self.tools,
            self.runner,
            redo_captions,
        )

    def write_corrected_captions(self) -> None:
        self.folder.create()
        (self.folder.path / "legenda.srt").write_text(
            format_srt([CaptionBlock(0.0, 0.9, "olha lá")]), encoding="utf-8"
        )


@pytest.fixture
def studio(tmp_path: Path) -> Studio:
    takes_dir = tmp_path / "clipes"
    takes_dir.mkdir()
    for name in ["reels-1.mp4", "reels-1.video.mp4", "reels-1.game.wav"]:
        (takes_dir / name).write_bytes(b"part")
    (takes_dir / "reels-1.voice.wav").write_bytes(VOICE_BYTES)
    take = ReelsTake.from_mixed(takes_dir / "reels-1.mp4")
    return Studio(
        take,
        ClipFolder(take.mixed_path, takes_dir),
        FakeRunner(),
        FakeTranscriber(),
        ExportTools("ffmpeg", "ffprobe", tmp_path / "fonts"),
    )


def test_the_voice_of_the_take_becomes_the_narration(studio: Studio) -> None:
    studio.edit()

    assert studio.folder.narration_path.read_bytes() == VOICE_BYTES


def test_the_scene_joins_the_silent_picture_with_the_game_sound(studio: Studio) -> None:
    studio.edit()

    scene_command = studio.runner.command_writing("cena.mp4")
    inputs = [scene_command[5], scene_command[7]]
    assert inputs == [str(studio.take.video_path), str(studio.take.game_audio_path)]


def test_without_game_sound_the_silent_picture_is_the_scene(studio: Studio) -> None:
    take = studio.take
    silent_take = ReelsTake(take.mixed_path, take.video_path, None, take.voice_path)

    studio.edit(silent_take)

    assert str(take.video_path) in studio.runner.command_writing("final.mp4")


def test_the_final_video_is_made_from_the_scene(studio: Studio) -> None:
    studio.edit()

    assert str(studio.folder.path / "cena.mp4") in studio.runner.command_writing("final.mp4")


def test_the_final_video_never_uses_the_mixed_take(studio: Studio) -> None:
    studio.edit()

    assert str(studio.take.mixed_path) not in studio.runner.command_writing("final.mp4")


def test_the_music_of_the_take_goes_into_the_final_video(studio: Studio) -> None:
    music_path = studio.take.mixed_path.with_name("reels-1.music.wav")
    music_path.write_bytes(b"part")

    studio.edit(ReelsTake.from_mixed(studio.take.mixed_path))

    assert str(music_path) in studio.runner.command_writing("final.mp4")


def test_the_final_video_uses_the_levels_saved_for_the_take(studio: Studio) -> None:
    save_mix_levels(MixLevels(voice_percent=130), studio.folder.path)

    studio.edit()

    assert "volume=1.30" in " ".join(studio.runner.command_writing("final.mp4"))


def test_transcribes_the_narration_when_there_are_no_captions(studio: Studio) -> None:
    edited = studio.edit()

    assert (edited.transcribed, studio.transcriber.heard) == (True, [studio.folder.narration_path])


def test_keeps_the_captions_her_creator_corrected(studio: Studio) -> None:
    studio.write_corrected_captions()

    edited = studio.edit()

    assert (edited.transcribed, studio.transcriber.heard) == (False, [])


def test_redoing_the_captions_transcribes_again(studio: Studio) -> None:
    studio.write_corrected_captions()

    studio.edit(redo_captions=True)

    assert studio.transcriber.heard == [studio.folder.narration_path]


def test_checks_frames_of_the_final_video(studio: Studio) -> None:
    edited = studio.edit()

    assert {check.frame_path.parent.name for check in edited.checks} == {"verificacao"}


def test_a_check_without_a_visible_caption_does_not_pass(studio: Studio) -> None:
    assert not studio.edit().passed


def test_makes_a_review_video_from_the_final_video(studio: Studio) -> None:
    studio.edit()

    review_command = studio.runner.command_writing("revisao.ogv")
    assert str(studio.folder.path / "final.mp4") in review_command


def test_writes_what_her_creator_said(studio: Studio) -> None:
    edited = studio.edit()

    assert edited.narration_text_path.read_text(encoding="utf-8") == "olha só"


def test_the_narration_text_follows_the_corrected_captions(studio: Studio) -> None:
    studio.write_corrected_captions()

    edited = studio.edit()

    assert edited.narration_text_path.read_text(encoding="utf-8") == "olha lá"
