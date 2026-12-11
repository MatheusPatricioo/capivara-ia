from pathlib import Path

import pytest
from PIL import Image, ImageDraw

from studio.caption_check import CaptionCheck, bright_box, moments_to_check
from studio.captions import Word
from studio.safe_area import Box


def block(text: str, start: float) -> list[Word]:
    return [Word(text, start, start + 1.0)]


def check_with(box: Box | None) -> CaptionCheck:
    return CaptionCheck(1.0, "olha", Path("quadro-01.png"), box)


def test_checks_the_middle_of_the_first_and_last_blocks() -> None:
    moments = moments_to_check([block("um", 0.0), block("dois", 2.0)])

    assert moments == [(0.5, "um"), (2.5, "dois")]


def test_always_checks_the_longest_block() -> None:
    captions = [block(f"b{index}", index * 2.0) for index in range(8)]
    captions[2] = block("o bloco mais comprido", 4.0)

    assert (4.5, "o bloco mais comprido") in moments_to_check(captions)


def test_checks_at_most_four_moments() -> None:
    captions = [block(f"b{index}", index * 2.0) for index in range(10)]

    assert len(moments_to_check(captions)) == 4


def test_a_caption_inside_the_free_area_passes() -> None:
    assert check_with(Box(200, 1100, 800, 1200)).passed


def test_a_caption_reaching_the_reels_band_fails() -> None:
    assert not check_with(Box(200, 1150, 800, 1300)).passed


def test_a_caption_under_the_tiktok_buttons_fails() -> None:
    assert not check_with(Box(200, 1100, 1000, 1200)).passed


def test_a_caption_pulled_to_the_left_edge_fails() -> None:
    assert not check_with(Box(100, 1100, 800, 1200)).passed


def test_a_tiny_caption_fails() -> None:
    assert not check_with(Box(400, 1180, 600, 1200)).passed


def test_a_moment_without_captions_fails() -> None:
    assert not check_with(None).passed


@pytest.fixture
def caption_image(tmp_path: Path) -> Path:
    image = Image.new("RGB", (1080, 1920), "black")
    ImageDraw.Draw(image).rectangle((300, 1100, 700, 1199), fill="white")
    image_path = tmp_path / "legenda.png"
    image.save(image_path)
    return image_path


def test_finds_where_the_captions_were_drawn(caption_image: Path) -> None:
    assert bright_box(caption_image) == Box(300, 1100, 701, 1200)


def test_a_black_frame_has_no_captions(tmp_path: Path) -> None:
    black_path = tmp_path / "preto.png"
    Image.new("RGB", (1080, 1920), "black").save(black_path)

    assert bright_box(black_path) is None
