import pytest

from src.domain.post import MAX_CAPTION_LENGTH, MAX_HASHTAGS, InvalidPostError, PostSuggestion


def test_keeps_the_caption_without_surrounding_spaces() -> None:
    post = PostSuggestion.create("  Olha eu no jardim!  ", ["capivara"])

    assert post.caption == "Olha eu no jardim!"


def test_an_empty_caption_is_not_a_post() -> None:
    with pytest.raises(InvalidPostError):
        PostSuggestion.create("   ", ["capivara"])


def test_hashtags_start_with_a_hash() -> None:
    post = PostSuggestion.create("Oi!", ["capivara", "#natureza"])

    assert post.hashtags == ("#capivara", "#natureza")


def test_hashtags_lose_spaces_and_punctuation() -> None:
    post = PostSuggestion.create("Oi!", ["vaga lumes!", "#Ciência"])

    assert post.hashtags == ("#vagalumes", "#ciência")


def test_repeated_and_empty_hashtags_are_dropped() -> None:
    post = PostSuggestion.create("Oi!", ["capivara", "#Capivara", "#", ""])

    assert post.hashtags == ("#capivara",)


def test_keeps_at_most_the_allowed_hashtags() -> None:
    post = PostSuggestion.create("Oi!", [f"tag{number}" for number in range(20)])

    assert len(post.hashtags) == MAX_HASHTAGS


def test_caption_and_hashtags_fit_the_instagram_limit() -> None:
    post = PostSuggestion.create("a" * 5000, ["capivara"])

    assert len(post.caption) + len(" ".join(post.hashtags)) + 2 <= MAX_CAPTION_LENGTH


def test_hashtags_written_in_the_caption_leave_the_caption() -> None:
    post = PostSuggestion.create("Olha os vaga-lumes! ✨ #capivara #noite", ["capivara"])

    assert post.caption == "Olha os vaga-lumes! ✨"


def test_hashtags_written_in_the_caption_join_the_hashtags() -> None:
    post = PostSuggestion.create("Olha os vaga-lumes! #capivara #noite", ["capivara"])

    assert post.hashtags == ("#capivara", "#noite")


def test_a_caption_of_only_hashtags_is_not_a_post() -> None:
    with pytest.raises(InvalidPostError):
        PostSuggestion.create("#capivara #noite", [])
