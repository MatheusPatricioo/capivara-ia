from pathlib import Path

import pytest

from studio.captions import (
    CaptionBlock,
    Word,
    format_srt,
    group_into_blocks,
    load_words,
    parse_srt,
    save_words,
)


def spoken(*texts: str, gap: float = 0.1, start: float = 0.0) -> list[Word]:
    """Words of 0.3 s each, with the given gap between them."""
    words = []
    for text in texts:
        words.append(Word(text, round(start, 3), round(start + 0.3, 3)))
        start += 0.3 + gap
    return words


def block_texts(blocks: list[CaptionBlock]) -> list[str]:
    return [block.text for block in blocks]


def test_a_block_holds_at_most_four_words() -> None:
    blocks = group_into_blocks(spoken("olha", "só", "a", "capivara", "indo", "pro", "lago"))

    assert block_texts(blocks) == ["olha só a capivara", "indo pro lago"]


def test_a_sentence_end_closes_the_block() -> None:
    blocks = group_into_blocks(spoken("ela", "acordou.", "Agora", "vai", "pesquisar"))

    assert block_texts(blocks) == ["ela acordou.", "Agora vai pesquisar"]


def test_a_comma_closes_a_block_that_already_has_two_words() -> None:
    blocks = group_into_blocks(spoken("de", "manhã,", "ela", "come", "capim"))

    assert block_texts(blocks) == ["de manhã,", "ela come capim"]


def test_a_comma_after_one_word_keeps_the_block_open() -> None:
    blocks = group_into_blocks(spoken("então,", "ela", "dormiu", "cedo"))

    assert block_texts(blocks) == ["então, ela dormiu cedo"]


def test_a_long_pause_starts_a_new_block() -> None:
    words = spoken("oi", "gente") + spoken("hoje", "tem", "novidade", start=2.0)

    assert block_texts(group_into_blocks(words)) == ["oi gente", "hoje tem novidade"]


def test_a_lone_word_joins_the_block_before_when_there_is_room() -> None:
    blocks = group_into_blocks(spoken("ela", "dormiu", "cedo."))

    assert block_texts(blocks) == ["ela dormiu cedo."]


def test_a_lone_word_takes_the_last_word_of_a_full_block_along() -> None:
    blocks = group_into_blocks(spoken("desenhar", "e", "passear", "pelo", "lago."))

    assert block_texts(blocks) == ["desenhar e passear", "pelo lago."]


def test_a_lone_word_after_a_sentence_end_stays_alone() -> None:
    blocks = group_into_blocks(spoken("ela", "dormiu.", "Fim."))

    assert block_texts(blocks) == ["ela dormiu.", "Fim."]


def test_a_lone_word_after_a_long_pause_stays_alone() -> None:
    words = spoken("ela", "dormiu") + spoken("zzz", start=3.0)

    assert block_texts(group_into_blocks(words)) == ["ela dormiu", "zzz"]


def test_a_block_spans_from_its_first_to_its_last_word() -> None:
    block = group_into_blocks(spoken("bom", "dia"))[0]

    assert (block.start, block.end) == (0.0, 0.7)


def test_writes_numbered_srt_blocks() -> None:
    srt = format_srt([CaptionBlock(1.23, 62.5, "oi gente")])

    assert srt == "1\n00:00:01,230 --> 00:01:02,500\noi gente\n"


def test_reads_back_what_it_wrote() -> None:
    blocks = [CaptionBlock(0.0, 0.7, "bom dia"), CaptionBlock(1.0, 2.25, "ela acordou.")]

    assert parse_srt(format_srt(blocks)) == blocks


def test_reads_hand_edited_srt_with_dots_and_lines_without_numbers() -> None:
    srt = (
        "00:00:01.000 --> 00:00:02.000\nela comeu\ncapim\n\n\n"
        "2\n00:00:03,000 --> 00:00:04,000\nfim\n"
    )

    assert parse_srt(srt) == [
        CaptionBlock(1.0, 2.0, "ela comeu capim"),
        CaptionBlock(3.0, 4.0, "fim"),
    ]


def test_a_block_whose_text_was_erased_is_dropped() -> None:
    srt = "1\n00:00:01,000 --> 00:00:02,000\n\n2\n00:00:03,000 --> 00:00:04,000\nfica\n"

    assert parse_srt(srt) == [CaptionBlock(3.0, 4.0, "fica")]


def test_keeps_the_words_and_their_times(tmp_path: Path) -> None:
    words = [Word("capivara", 0.5, 1.1), Word("é", 1.2, 1.3)]
    words_file = tmp_path / "palavras.json"

    save_words(words, words_file)

    assert load_words(words_file) == words


@pytest.mark.parametrize("accented", ["é", "manhã", "coração"])
def test_keeps_accents_readable_in_the_words_file(tmp_path: Path, accented: str) -> None:
    words_file = tmp_path / "palavras.json"

    save_words([Word(accented, 0.0, 0.5)], words_file)

    assert accented in words_file.read_text(encoding="utf-8")
