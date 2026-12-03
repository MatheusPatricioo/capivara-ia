import pytest

from studio.edit_reels import music_cut_of, parse_arguments
from studio.take_sound import MusicCut

TAKE = "reels-2026-12-02-161036.mp4"


def test_without_music_options_the_music_is_not_cut() -> None:
    assert music_cut_of(parse_arguments([TAKE])) is None


def test_the_music_options_make_a_cut() -> None:
    options = parse_arguments([TAKE, "--musica-de", "5", "--musica-ate", "20", "--musica-em", "3"])

    assert music_cut_of(options) == MusicCut(5.0, 20.0, 3.0)


def test_a_cut_only_at_the_end_starts_at_the_song_start() -> None:
    options = parse_arguments([TAKE, "--musica-ate", "20"])

    assert music_cut_of(options) == MusicCut(0.0, 20.0, 0.0)


def test_removing_the_music_and_cutting_it_together_is_refused(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit):
        parse_arguments([TAKE, "--sem-musica", "--musica-de", "10"])

    assert "não dá para cortar a música junto" in capsys.readouterr().err
