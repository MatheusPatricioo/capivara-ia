from studio.caption_timing import timed_words
from studio.captions import CaptionBlock, Word

HEARD = [
    Word("a", 0.62, 0.68),
    Word("capivá", 0.68, 0.96),
    Word("acordando.", 0.96, 1.44),
    Word("Agora", 1.96, 2.2),
]


def test_keeps_the_exact_times_when_the_words_are_the_ones_heard() -> None:
    block = CaptionBlock(0.62, 1.44, "a capivá acordando.")

    assert timed_words(block, HEARD) == HEARD[:3]


def test_a_spelling_fix_keeps_the_times_and_shows_the_corrected_text() -> None:
    block = CaptionBlock(0.62, 1.44, "A capivá, acordando!")

    assert timed_words(block, HEARD) == [
        Word("A", 0.62, 0.68),
        Word("capivá,", 0.68, 0.96),
        Word("acordando!", 0.96, 1.44),
    ]


def test_changed_words_share_the_block_time_by_length() -> None:
    block = CaptionBlock(1.0, 2.0, "capivara dorme")

    assert timed_words(block, HEARD) == [Word("capivara", 1.0, 1.615), Word("dorme", 1.615, 2.0)]


def test_without_the_words_file_the_time_is_shared_too() -> None:
    block = CaptionBlock(0.0, 1.0, "oi oi")

    assert timed_words(block, []) == [Word("oi", 0.0, 0.5), Word("oi", 0.5, 1.0)]
