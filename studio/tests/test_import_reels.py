from pathlib import Path

import pytest

from studio.import_reels import (
    parse_arguments,
    parse_piece_range,
    sources_of,
    video_pieces,
    voice_pieces,
)
from studio.reels_importing import MediaPiece

WALK = Path("passeio.mp4")
FOLDERS = Path("pastas.mp4")


def test_a_range_keeps_its_start_and_end() -> None:
    assert parse_piece_range("12-18") == (12.0, 18.0)


def test_a_range_without_an_end_goes_to_the_end_of_the_video() -> None:
    assert parse_piece_range("12-") == (12.0, None)


def test_a_range_without_a_start_begins_at_the_start_of_the_video() -> None:
    assert parse_piece_range("-18") == (None, 18.0)


def test_a_comma_works_as_the_decimal_point() -> None:
    assert parse_piece_range("2,5-4") == (2.5, 4.0)


def test_a_range_without_a_dash_is_reported() -> None:
    with pytest.raises(ValueError, match="DE-ATE"):
        parse_piece_range("12")


def test_a_range_with_words_is_reported() -> None:
    with pytest.raises(ValueError, match="doze"):
        parse_piece_range("doze-18")


def test_videos_without_a_range_go_in_whole() -> None:
    assert video_pieces([WALK, FOLDERS], []) == (MediaPiece(WALK), MediaPiece(FOLDERS))


def test_a_range_cuts_only_the_video_with_its_number() -> None:
    pieces = video_pieces([WALK, FOLDERS], [["2", "12-18"]])

    assert pieces == (MediaPiece(WALK), MediaPiece(FOLDERS, 12.0, 18.0))


def test_a_range_for_a_video_that_does_not_exist_is_reported() -> None:
    with pytest.raises(ValueError, match="não existe o vídeo 3"):
        video_pieces([WALK, FOLDERS], [["3", "12-18"]])


def test_the_terminal_takes_several_videos_and_ranges() -> None:
    options = parse_arguments(["passeio.mp4", "pastas.mp4", "--trecho", "2", "-18"])

    assert (options.videos, options.trecho) == ([WALK, FOLDERS], [["2", "-18"]])


def test_the_terminal_chooses_where_the_music_starts() -> None:
    options = parse_arguments(["passeio.mp4", "--musica", "trilha.mp3", "--musica-de", "30"])

    assert sources_of(options).music_start_seconds == 30.0


def test_the_terminal_chooses_where_the_music_stops_and_comes_in() -> None:
    options = parse_arguments(
        ["passeio.mp4", "--musica", "trilha.mp3", "--musica-ate", "52", "--musica-em", "3"]
    )

    sources = sources_of(options)

    assert (sources.music_end_seconds, sources.music_delay_seconds) == (52.0, 3.0)


def test_the_terminal_takes_several_narrations_in_order() -> None:
    options = parse_arguments(["passeio.mp4", "--audio", "voz1.wav", "--audio", "voz2.wav"])

    assert sources_of(options).voices == (
        MediaPiece(Path("voz1.wav")),
        MediaPiece(Path("voz2.wav")),
    )


def test_a_narration_range_cuts_only_its_recording() -> None:
    pieces = voice_pieces([Path("voz1.wav"), Path("voz2.wav")], [["2", "0-9"]])

    assert pieces[1] == MediaPiece(Path("voz2.wav"), 0.0, 9.0)


def test_a_narration_range_for_a_recording_that_is_not_there_is_reported() -> None:
    with pytest.raises(ValueError, match="não existe o áudio 2"):
        voice_pieces([Path("voz1.wav")], [["2", "0-9"]])
