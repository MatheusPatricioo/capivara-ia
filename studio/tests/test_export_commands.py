from pathlib import Path

import pytest

from studio.export_commands import (
    DUCKING,
    BackgroundMusic,
    MusicPiece,
    VideoCut,
    filter_path,
    import_audio,
    import_music_piece,
    import_picture,
    import_videos_sound,
    measure_mix,
    mux_scene,
    render_audio_proxy,
    render_final,
    render_import_preview,
    render_review_video,
)
from studio.mix_levels import MixLevels

CLIP = Path("D:/clipes/reels-1.mp4")
NARRATION = Path("D:/clipes/reels-1/narracao.wav")
FONTS = Path("D:/capivara-ia/studio/fonts")
MUSIC = Path("D:/clipes/reels-1.music.wav")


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
    assert filter_path(FONTS) == "'D\\:/capivara-ia/studio/fonts'"


def test_burns_the_captions_with_the_studio_font(with_game_sound: list[str]) -> None:
    assert "ass=legenda.ass:fontsdir='D\\:/capivara-ia/studio/fonts'" in graph_of(with_game_sound)


def test_fits_the_picture_to_1080_by_1920_at_30_fps(with_game_sound: list[str]) -> None:
    assert "scale=1080:1920" in graph_of(with_game_sound) and "fps=30" in graph_of(with_game_sound)


def test_ducks_the_game_under_the_voice(with_game_sound: list[str]) -> None:
    assert "[game][gamekey]sidechaincompress" in graph_of(with_game_sound)


def test_brings_the_mix_to_the_target_before_the_limiter(with_game_sound: list[str]) -> None:
    assert "normalize=0,MIX,aresample=48000,alimiter" in graph_of(with_game_sound)


def test_the_limiter_never_raises_the_level_back(with_game_sound: list[str]) -> None:
    assert "alimiter=limit=0.84:level=disabled" in graph_of(with_game_sound)


def test_a_clip_without_sound_uses_only_the_voice() -> None:
    assert "[0:a]" not in graph_of(render(clip_has_audio=False))


def test_without_music_there_is_no_third_input(with_game_sound: list[str]) -> None:
    assert "[2:a]" not in graph_of(with_game_sound)


@pytest.fixture
def with_music() -> list[str]:
    """A 10-second clip with game sound and a song, the voice at 150% and the song at 40%."""
    return render_final(
        "ffmpeg", CLIP, NARRATION, "VOICE", "MIX", True, FONTS, Path("final.mp4"),
        music=BackgroundMusic(MUSIC, clip_seconds=10.0),
        levels=MixLevels(voice_percent=150, music_percent=40),
    )  # fmt: skip


def test_the_music_is_the_third_input(with_music: list[str]) -> None:
    inputs = [with_music[index + 1] for index, part in enumerate(with_music) if part == "-i"]

    assert inputs == [str(CLIP), str(NARRATION), str(MUSIC)]


def test_ducks_the_music_under_the_voice(with_music: list[str]) -> None:
    assert "[music][musickey]sidechaincompress" in graph_of(with_music)


def test_mixes_the_voice_the_game_and_the_music(with_music: list[str]) -> None:
    assert "[voice][gameducked][musicducked]amix=inputs=3" in graph_of(with_music)


def test_the_music_fades_out_over_the_last_two_seconds(with_music: list[str]) -> None:
    assert "afade=t=out:st=8.000:d=2.0" in graph_of(with_music)


def test_sets_the_music_to_its_level_after_ducking_it(with_music: list[str]) -> None:
    assert f"[music][musickey]{DUCKING},volume=0.40[musicducked]" in graph_of(with_music)


def test_the_music_reaches_the_ducking_at_its_own_volume(with_music: list[str]) -> None:
    assert "d=2.0[music]" in graph_of(with_music)


def test_sets_the_voice_to_its_level_after_it_keys_the_ducking(with_music: list[str]) -> None:
    assert "[voicefull]volume=1.50[voice]" in graph_of(with_music)


def test_measures_the_mix_with_the_music_too() -> None:
    command = measure_mix(
        "ffmpeg", CLIP, NARRATION, "VOICE", True, BackgroundMusic(MUSIC, clip_seconds=10.0)
    )

    assert "[musicducked]" in graph_of(command)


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


WHOLE_WALK = VideoCut(Path("passeio.mov"), 0.0, 8.0, has_sound=True)
SILENT_FOLDERS_PIECE = VideoCut(Path("pastas.mp4"), 12.0, 6.0, has_sound=False)
JOINED = [WHOLE_WALK, SILENT_FOLDERS_PIECE]


def test_an_imported_picture_is_fitted_over_a_blurred_copy_of_itself() -> None:
    arguments = import_picture("ffmpeg", [WHOLE_WALK], Path("reels-1.video.mp4"))

    assert "boxblur" in graph_of(arguments) and "overlay=(W-w)/2:(H-h)/2" in graph_of(arguments)


def test_an_imported_picture_is_silent() -> None:
    arguments = import_picture("ffmpeg", [WHOLE_WALK], Path("reels-1.video.mp4"))

    assert "-an" in arguments


def test_each_imported_video_is_read_only_over_its_cut() -> None:
    arguments = import_picture("ffmpeg", JOINED, Path("reels-1.video.mp4"))

    assert "-ss 12.000 -t 6.000 -i pastas.mp4" in " ".join(arguments)


def test_the_imported_pieces_are_joined_in_order() -> None:
    arguments = import_picture("ffmpeg", JOINED, Path("reels-1.video.mp4"))

    assert "[picture0][picture1]concat=n=2:v=1:a=0[joined]" in graph_of(arguments)


def test_the_last_frame_holds_still_for_the_frozen_seconds() -> None:
    arguments = import_picture("ffmpeg", JOINED, Path("reels-1.video.mp4"), frozen_seconds=6.4)

    assert "[joined]tpad=stop_mode=clone:stop_duration=6.400[video]" in graph_of(arguments)


def test_nothing_is_frozen_when_the_video_is_long_enough() -> None:
    arguments = import_picture("ffmpeg", JOINED, Path("reels-1.video.mp4"))

    assert "[joined]null[video]" in graph_of(arguments)


def test_each_imported_picture_lasts_exactly_its_cut() -> None:
    arguments = import_picture("ffmpeg", JOINED, Path("reels-1.video.mp4"))

    padded_and_trimmed = "tpad=stop_mode=clone:stop_duration=6.000,trim=duration=6.000"
    assert f"[fitted1]{padded_and_trimmed}" in graph_of(arguments)


def test_the_joined_sound_goes_silent_after_the_last_cut() -> None:
    arguments = import_videos_sound("ffmpeg", JOINED, Path("reels-1.voice.wav"), 20.0)

    assert "[joined]apad[sound]" in graph_of(arguments)


def test_the_import_preview_has_no_captions() -> None:
    arguments = render_import_preview(
        "ffmpeg", Path("cena.mp4"), Path("voz.wav"), True, Path("previa.ogv")
    )

    assert "legenda.ass" not in graph_of(arguments)


def test_the_import_preview_is_in_the_format_godot_plays() -> None:
    arguments = render_import_preview(
        "ffmpeg", Path("cena.mp4"), Path("voz.wav"), True, Path("previa.ogv")
    )

    assert "-c:v libtheora" in " ".join(arguments)


def test_a_silent_piece_becomes_silence_as_long_as_it() -> None:
    arguments = import_videos_sound("ffmpeg", JOINED, Path("reels-1.voice.wav"), 14.0)

    assert "anullsrc=r=48000:cl=stereo,atrim=duration=6.000" in graph_of(arguments)


def test_a_piece_sound_is_padded_to_the_piece_so_the_next_stays_in_sync() -> None:
    arguments = import_videos_sound("ffmpeg", JOINED, Path("reels-1.voice.wav"), 14.0)

    assert "apad,atrim=duration=8.000" in graph_of(arguments)


def test_the_joined_sound_lasts_exactly_the_given_length() -> None:
    arguments = import_videos_sound("ffmpeg", JOINED, Path("reels-1.voice.wav"), 14.0)

    assert "-t 14.000" in " ".join(arguments)


def test_an_imported_sound_is_padded_and_cut_to_the_given_length() -> None:
    arguments = import_audio("ffmpeg", Path("voz.m4a"), Path("reels-1.voice.wav"), 8.0)

    assert "-af apad -t 8.000" in " ".join(arguments)


def test_the_review_video_keeps_the_sound_in_vorbis() -> None:
    arguments = render_review_video("ffmpeg", Path("final.mp4"), Path("revisao.ogv"))

    assert "-c:a libvorbis" in " ".join(arguments)


def test_an_imported_sound_can_start_later_in_its_source() -> None:
    arguments = import_audio("ffmpeg", Path("trilha.mp3"), Path("reels-1.music.wav"), 8.0, 30.0)

    assert "-ss 30.000 -i trilha.mp3" in " ".join(arguments)


@pytest.fixture
def audio_proxy_command() -> str:
    return " ".join(
        render_audio_proxy("ffmpeg", Path("voz.m4a"), Path("som.ogg"), Path("onda.png"))
    )


def test_the_audio_proxy_is_in_a_format_godot_plays(audio_proxy_command: str) -> None:
    assert "-c:a libvorbis" in audio_proxy_command


def test_the_audio_proxy_draws_the_waveform_of_the_sound(audio_proxy_command: str) -> None:
    assert "showwavespic" in audio_proxy_command


def test_the_sound_is_decoded_once_for_the_copy_and_the_waveform(audio_proxy_command: str) -> None:
    assert audio_proxy_command.count("-i ") == 1


@pytest.fixture
def music_piece_command() -> str:
    piece = MusicPiece(start_seconds=30.0, end_seconds=40.0, delay_seconds=2.5)
    command = import_music_piece("ffmpeg", Path("trilha.mp3"), Path("musica.wav"), 20.0, piece)
    return " ".join(command)


def test_only_the_chosen_piece_of_the_song_is_read(music_piece_command: str) -> None:
    assert "-ss 30.000 -t 10.000 -i trilha.mp3" in music_piece_command


def test_the_piece_comes_in_after_its_delay(music_piece_command: str) -> None:
    assert "adelay=2500:all=1" in music_piece_command


def test_the_piece_fades_out_in_its_last_second(music_piece_command: str) -> None:
    assert "afade=t=out:st=9.000:d=1.000" in music_piece_command


def test_the_piece_lasts_as_long_as_the_take(music_piece_command: str) -> None:
    assert music_piece_command.endswith("-t 20.000 -ar 48000 -c:a pcm_s16le musica.wav")
