from pathlib import Path

import pytest

from studio.mix_levels import (
    MixLevels,
    MixLevelsError,
    load_mix_levels,
    mix_levels_path,
    save_mix_levels,
)


def test_a_folder_without_a_mix_file_has_the_normal_levels(tmp_path: Path) -> None:
    assert load_mix_levels(tmp_path) == MixLevels(100, 100, 20)


def test_saved_levels_come_back_the_same(tmp_path: Path) -> None:
    save_mix_levels(MixLevels(120, 40, 35), tmp_path)

    assert load_mix_levels(tmp_path) == MixLevels(120, 40, 35)


def test_the_file_uses_names_her_creator_can_edit_by_hand(tmp_path: Path) -> None:
    save_mix_levels(MixLevels(120, 40, 35), tmp_path)

    text = mix_levels_path(tmp_path).read_text(encoding="utf-8")
    assert text == '{"voz": 120, "som_do_video": 40, "musica": 35}\n'


def test_a_level_left_out_of_the_file_stays_normal(tmp_path: Path) -> None:
    mix_levels_path(tmp_path).write_text('{"musica": 50}', encoding="utf-8")

    assert load_mix_levels(tmp_path) == MixLevels(100, 100, 50)


def test_an_unreadable_file_is_reported(tmp_path: Path) -> None:
    mix_levels_path(tmp_path).write_text("voz = 100", encoding="utf-8")

    with pytest.raises(MixLevelsError, match="mixagem.json"):
        load_mix_levels(tmp_path)


def test_a_level_above_the_maximum_is_refused() -> None:
    with pytest.raises(MixLevelsError, match="da música"):
        MixLevels(music_percent=250)


def test_a_negative_level_is_refused() -> None:
    with pytest.raises(MixLevelsError, match="da voz"):
        MixLevels(voice_percent=-10)


def test_a_percent_becomes_a_gain_for_ffmpeg() -> None:
    assert MixLevels(music_percent=20).music_gain == pytest.approx(0.2)
