from pathlib import Path

import pytest

from studio.export_commands import (
    filter_path,
    measure_mix,
    mux_scene,
    render_final,
    render_review_video,
)

CLIP = Path("D:/clipes/reels-1.mp4")
NARRATION = Path("D:/clipes/reels-1/narracao.wav")
FONTS = Path("D:/corvo-ia/studio/fonts")


def render(clip_has_audio: bool) -> list[str]:
    return render_final(
        "ffmpeg", CLIP, NARRATION, "VOICE", "MIX", clip_has_audio, FONTS, Path("final.mp4")
    )


def graph_of(arguments: list[str]) -> str:
    return arguments[arguments.index("-filter_complex") + 1]


@pytest.fixture
def with_game_sound() -> list[str]:
    return render(clip_has_audio=True)


def test_escapes_the_drive_colon_in_a_filter_path() -> None:
    assert filter_path(FONTS) == "'D\\:/corvo-ia/studio/fonts'"


def test_burns_the_captions_with_the_studio_font(with_game_sound: list[str]) -> None:
    assert "ass=legenda.ass:fontsdir='D\\:/corvo-ia/studio/fonts'" in graph_of(with_game_sound)


def test_fits_the_picture_to_1080_by_1920_at_30_fps(with_game_sound: list[str]) -> None:
    assert "scale=1080:1920" in graph_of(with_game_sound) and "fps=30" in graph_of(with_game_sound)


def test_ducks_the_game_under_the_voice(with_game_sound: list[str]) -> None:
    assert "[game][voicekey]sidechaincompress" in graph_of(with_game_sound)


def test_brings_the_mix_to_the_target_before_the_limiter(with_game_sound: list[str]) -> None:
    assert "normalize=0,MIX,aresample=48000,alimiter" in graph_of(with_game_sound)


def test_the_limiter_never_raises_the_level_back(with_game_sound: list[str]) -> None:
    assert "alimiter=limit=0.84:level=disabled" in graph_of(with_game_sound)


def test_a_clip_without_sound_uses_only_the_voice() -> None:
    assert "[0:a]" not in graph_of(render(clip_has_audio=False))


def test_encodes_h264_veryfast_with_aac(with_game_sound: list[str]) -> None:
    command = " ".join(with_game_sound)

    assert "-c:v libx264 -preset veryfast" in command and "-c:a aac" in command


def test_measures_the_mix_without_writing_a_file() -> None:
    command = measure_mix("ffmpeg", CLIP, NARRATION, "VOICE", clip_has_audio=True)

    assert command[-3:] == ["-f", "null", "-"]


def test_the_scene_copies_the_picture_and_takes_only_the_game_sound() -> None:
    arguments = mux_scene(
        "ffmpeg", Path("reels-1.video.mp4"), Path("reels-1.game.wav"), Path("cena.mp4")
    )

    assert "-map 0:v -map 1:a -c:v copy" in " ".join(arguments)


def test_the_review_video_is_theora_for_godot() -> None:
    arguments = render_review_video("ffmpeg", Path("final.mp4"), Path("revisao.ogv"))

    assert "-c:v libtheora" in " ".join(arguments)


def test_the_review_video_keeps_the_sound_in_vorbis() -> None:
    arguments = render_review_video("ffmpeg", Path("final.mp4"), Path("revisao.ogv"))

    assert "-c:a libvorbis" in " ".join(arguments)
