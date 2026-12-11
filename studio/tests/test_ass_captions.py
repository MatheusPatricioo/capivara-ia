import pytest

from studio.ass_captions import FONT_NAME, FONT_SIZE, HIGHLIGHT, WHITE, build_ass
from studio.captions import Word


@pytest.fixture
def ass_text() -> str:
    return build_ass([[Word("olha", 0.0, 0.4), Word("só,", 0.5, 0.9)], [Word("fim", 61.25, 62.0)]])


def dialogues(ass_text: str) -> list[str]:
    return [line for line in ass_text.splitlines() if line.startswith("Dialogue:")]


def test_draws_on_a_stage_the_size_of_the_vertical_video(ass_text: str) -> None:
    assert "PlayResX: 1080\nPlayResY: 1920" in ass_text


def style_line(ass_text: str) -> str:
    return next(line for line in ass_text.splitlines() if line.startswith("Style:"))


def test_uses_the_big_rounded_font(ass_text: str) -> None:
    assert style_line(ass_text).startswith(f"Style: TikTok,{FONT_NAME},{FONT_SIZE},")


def test_centers_the_text_on_the_frame_above_the_reels_band_and_away_from_tiktok_buttons(
    ass_text: str,
) -> None:
    alignment_bottom_center = 2
    equal_side_margins = "182,182,710"

    assert style_line(ass_text).endswith(f",{alignment_bottom_center},{equal_side_margins},1")


def test_has_one_event_for_each_word(ass_text: str) -> None:
    assert len(dialogues(ass_text)) == 3


def test_lights_the_word_being_said(ass_text: str) -> None:
    assert dialogues(ass_text)[1].endswith(f"olha {{\\c{HIGHLIGHT}&}}só,{{\\c{WHITE}&}}")


def test_a_word_stays_lit_until_the_next_one_starts(ass_text: str) -> None:
    assert ",0:00:00.00,0:00:00.50," in dialogues(ass_text)[0]


def test_the_last_word_stays_lit_until_it_ends(ass_text: str) -> None:
    assert ",0:00:00.50,0:00:00.90," in dialogues(ass_text)[1]


def test_writes_times_past_a_minute(ass_text: str) -> None:
    assert ",0:01:01.25,0:01:02.00," in dialogues(ass_text)[2]


def test_braces_in_a_caption_never_become_formatting() -> None:
    ass_text = build_ass([[Word("{olá}\\N", 0.0, 1.0)]])

    assert "(olá)/N" in dialogues(ass_text)[0]
