from pathlib import Path

import pytest

from studio.captions import CaptionBlock, Word, format_srt, save_words
from studio.clip_folder import ClipFolder
from studio.finalizing import (
    ExportTools,
    FinalizingError,
    ToolOutput,
    finalize_clip,
)

CLIP_SECONDS = 10.0


def measurement(integrated_lufs: float) -> str:
    return (
        f'{{"input_i": "{integrated_lufs}", "input_tp": "-3.0", "input_lra": "4.0",'
        ' "input_thresh": "-27.0", "target_offset": "0.0"}'
    )


class FakeRunner:
    """Answers like ffmpeg and ffprobe: the voice measures -17 LUFS, the mix -15, the final
    video -14, and the clip has a sound stream."""

    def __init__(self) -> None:
        self.calls: list[tuple[list[str], Path | None]] = []
        self._measurements = iter([measurement(-17.0), measurement(-15.0), measurement(-14.0)])

    def run(self, arguments: list[str], cwd: Path | None = None) -> ToolOutput:
        self.calls.append((arguments, cwd))
        if arguments[0] == "ffprobe":
            return ToolOutput("1\n", "")
        if "null" in arguments:
            return ToolOutput("", next(self._measurements))
        return ToolOutput("", "")

    def command_writing(self, file_name: str) -> tuple[list[str], Path | None]:
        return next(call for call in self.calls if call[0][-1].endswith(file_name))


@pytest.fixture
def folder(tmp_path: Path) -> ClipFolder:
    clip_folder = ClipFolder(tmp_path / "reels-1.mp4", tmp_path)
    clip_folder.create()
    clip_folder.narration_path.write_bytes(b"RIFF")
    (clip_folder.path / "legenda.srt").write_text(
        format_srt([CaptionBlock(0.0, 0.9, "olha só")]), encoding="utf-8"
    )
    save_words([Word("olha", 0.0, 0.4), Word("só", 0.5, 0.9)], clip_folder.path / "palavras.json")
    return clip_folder


@pytest.fixture
def runner() -> FakeRunner:
    return FakeRunner()


@pytest.fixture
def tools(tmp_path: Path) -> ExportTools:
    return ExportTools("ffmpeg", "ffprobe", tmp_path / "fonts")


def test_writes_the_styled_captions_next_to_the_clip(
    folder: ClipFolder, tools: ExportTools, runner: FakeRunner
) -> None:
    finalize_clip(folder, CLIP_SECONDS, tools, runner)

    assert "Dialogue:" in (folder.path / "legenda.ass").read_text(encoding="utf-8")


def test_uses_the_word_times_heard_by_whisper(
    folder: ClipFolder, tools: ExportTools, runner: FakeRunner
) -> None:
    finalized = finalize_clip(folder, CLIP_SECONDS, tools, runner)

    assert finalized.captions == [[Word("olha", 0.0, 0.4), Word("só", 0.5, 0.9)]]


def test_renders_in_the_clip_folder_so_the_captions_are_found(
    folder: ClipFolder, tools: ExportTools, runner: FakeRunner
) -> None:
    finalize_clip(folder, CLIP_SECONDS, tools, runner)

    assert runner.command_writing("final.mp4")[1] == folder.path


def test_normalizes_the_mix_with_its_own_measurement(
    folder: ClipFolder, tools: ExportTools, runner: FakeRunner
) -> None:
    finalize_clip(folder, CLIP_SECONDS, tools, runner)

    graph = " ".join(runner.command_writing("final.mp4")[0])
    # The voice measured -17 LUFS (+3 dB to reach -14), the mix -15 LUFS (+1 dB).
    assert "volume=3.00dB" in graph and "volume=1.00dB" in graph


def test_the_cover_is_the_middle_of_the_clip_by_default(
    folder: ClipFolder, tools: ExportTools, runner: FakeRunner
) -> None:
    finalize_clip(folder, CLIP_SECONDS, tools, runner)

    cover_command = runner.command_writing("capa.jpg")[0]
    assert cover_command[cover_command.index("-ss") + 1] == "5.000"


def test_the_cover_moment_can_be_chosen(
    folder: ClipFolder, tools: ExportTools, runner: FakeRunner
) -> None:
    finalize_clip(folder, CLIP_SECONDS, tools, runner, cover_at_seconds=2.5)

    cover_command = runner.command_writing("capa.jpg")[0]
    assert cover_command[cover_command.index("-ss") + 1] == "2.500"


def test_reports_the_loudness_of_the_final_video(
    folder: ClipFolder, tools: ExportTools, runner: FakeRunner
) -> None:
    assert finalize_clip(folder, CLIP_SECONDS, tools, runner).final_lufs == -14.0


def test_never_writes_over_the_original_clip(
    folder: ClipFolder, tools: ExportTools, runner: FakeRunner
) -> None:
    finalize_clip(folder, CLIP_SECONDS, tools, runner)

    written_files = [arguments[-1] for arguments, _ in runner.calls if "-y" in arguments]
    assert str(folder.clip_path) not in written_files


def test_needs_the_narration(folder: ClipFolder, tools: ExportTools, runner: FakeRunner) -> None:
    folder.narration_path.unlink()

    with pytest.raises(FinalizingError, match="narração"):
        finalize_clip(folder, CLIP_SECONDS, tools, runner)


def test_needs_the_captions(folder: ClipFolder, tools: ExportTools, runner: FakeRunner) -> None:
    (folder.path / "legenda.srt").unlink()

    with pytest.raises(FinalizingError, match="legenda"):
        finalize_clip(folder, CLIP_SECONDS, tools, runner)
