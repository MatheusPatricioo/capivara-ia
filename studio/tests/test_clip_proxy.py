import os
from pathlib import Path

import pytest

from studio.clip_proxy import make_audio_proxy, make_clip_proxy, proxy_folder
from studio.export_commands import render_clip_proxy
from studio.finalizing import ToolOutput
from studio.reels_importing import MediaTools, ReelsImportError
from studio.tests.test_reels_importing import FakeRunner

TOOLS = MediaTools("ffmpeg", "ffprobe")


class ProxyRunner(FakeRunner):
    """Like FakeRunner, but writes every file the proxy command makes: the proxy and the
    filmstrip, not only the last one."""

    def run(self, arguments: list[str], cwd: Path | None = None) -> ToolOutput:
        output = super().run(arguments, cwd)
        for argument in arguments:
            if argument.endswith((".ogv", ".ogg", ".png")):
                Path(argument).write_bytes(b"part")
        return output


@pytest.fixture
def video_path(tmp_path: Path) -> Path:
    """A video of 8 s (the length FakeRunner answers)."""
    path = tmp_path / "pastas.mp4"
    path.write_bytes(b"recording")
    return path


@pytest.fixture
def cache_dir(tmp_path: Path) -> Path:
    return tmp_path / "cache"


def ffmpeg_calls(runner: FakeRunner) -> list[list[str]]:
    return [call for call in runner.calls if call[0] == "ffmpeg"]


def test_the_proxy_is_kept_in_the_video_own_cache_folder(video_path: Path, cache_dir: Path) -> None:
    proxy = make_clip_proxy(video_path, cache_dir, TOOLS, FakeRunner())

    assert proxy.proxy_path.parent == proxy_folder(video_path, cache_dir)


def test_the_proxy_knows_the_video_length(video_path: Path, cache_dir: Path) -> None:
    assert make_clip_proxy(video_path, cache_dir, TOOLS, FakeRunner()).seconds == 8.0


def test_the_same_video_again_is_not_converted_again(video_path: Path, cache_dir: Path) -> None:
    make_clip_proxy(video_path, cache_dir, TOOLS, ProxyRunner())
    runner = ProxyRunner()

    make_clip_proxy(video_path, cache_dir, TOOLS, runner)

    assert ffmpeg_calls(runner) == []


def test_a_changed_video_gets_a_new_proxy(video_path: Path, cache_dir: Path) -> None:
    first = make_clip_proxy(video_path, cache_dir, TOOLS, FakeRunner())
    video_path.write_bytes(b"recorded again, longer")
    os.utime(video_path, ns=(1, 1))

    second = make_clip_proxy(video_path, cache_dir, TOOLS, FakeRunner())

    assert second.proxy_path != first.proxy_path


def test_a_missing_video_is_reported(cache_dir: Path, tmp_path: Path) -> None:
    with pytest.raises(ReelsImportError, match="sumiu.mp4"):
        make_clip_proxy(tmp_path / "sumiu.mp4", cache_dir, TOOLS, FakeRunner())


@pytest.fixture
def proxy_command() -> str:
    """The command for a 27.6 s video and a strip of 10 frames."""
    arguments = render_clip_proxy(
        "ffmpeg", Path("pastas.mp4"), 27.6, 10, Path("proxy.ogv"), Path("quadros.png")
    )
    return " ".join(arguments)


def test_the_proxy_is_in_the_format_godot_plays(proxy_command: str) -> None:
    assert "-c:v libtheora" in proxy_command


def test_the_proxy_has_a_key_frame_every_second_to_seek_at_once(proxy_command: str) -> None:
    assert "-g 15" in proxy_command


def test_the_proxy_keeps_the_sound_only_when_there_is_one(proxy_command: str) -> None:
    assert "-map 0:a:0?" in proxy_command


def test_the_video_is_decoded_once_for_the_proxy_and_the_filmstrip(proxy_command: str) -> None:
    assert proxy_command.count("-i ") == 1


def test_the_filmstrip_spreads_its_frames_over_the_whole_video(proxy_command: str) -> None:
    assert "fps=10/27.600" in proxy_command


def test_the_filmstrip_puts_the_frames_side_by_side(proxy_command: str) -> None:
    assert "tile=10x1" in proxy_command


@pytest.fixture
def narration_path(tmp_path: Path) -> Path:
    path = tmp_path / "voz.m4a"
    path.write_bytes(b"recording")
    return path


def test_the_sound_proxy_is_kept_in_the_sound_own_cache_folder(
    narration_path: Path, cache_dir: Path
) -> None:
    proxy = make_audio_proxy(narration_path, cache_dir, TOOLS, ProxyRunner())

    assert proxy.waveform_path.parent == proxy_folder(narration_path, cache_dir)


def test_the_same_sound_again_is_not_converted_again(narration_path: Path, cache_dir: Path) -> None:
    make_audio_proxy(narration_path, cache_dir, TOOLS, ProxyRunner())
    runner = ProxyRunner()

    make_audio_proxy(narration_path, cache_dir, TOOLS, runner)

    assert ffmpeg_calls(runner) == []


def test_a_missing_sound_is_reported(cache_dir: Path, tmp_path: Path) -> None:
    with pytest.raises(ReelsImportError, match="sumiu.m4a"):
        make_audio_proxy(tmp_path / "sumiu.m4a", cache_dir, TOOLS, ProxyRunner())
