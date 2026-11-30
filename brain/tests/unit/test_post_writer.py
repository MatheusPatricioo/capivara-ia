import pytest

from src.application.post_writer import NO_NARRATION, PostWriter
from src.domain.language_model import ChatMessage, LanguageModelError, StructuredReply

POST_PROMPT = "Narração: {narration}"


class FakeStructuredModel:
    def __init__(self, data: dict[str, object]) -> None:
        self._data = data
        self.received: list[ChatMessage] = []

    def complete_json(
        self, messages: list[ChatMessage], schema: dict[str, object]
    ) -> StructuredReply:
        self.received = messages
        return StructuredReply(data=self._data)


@pytest.fixture
def model() -> FakeStructuredModel:
    return FakeStructuredModel({"caption": "Fui ver os vaga-lumes!", "hashtags": ["capivara"]})


@pytest.fixture
def writer(model: FakeStructuredModel) -> PostWriter:
    return PostWriter(model, "Você é a capivara.", POST_PROMPT)


def test_suggests_the_caption_the_model_wrote(writer: PostWriter) -> None:
    assert writer.suggest("hoje ela viu vaga-lumes").caption == "Fui ver os vaga-lumes!"


def test_suggests_the_hashtags_the_model_wrote(writer: PostWriter) -> None:
    assert writer.suggest("hoje ela viu vaga-lumes").hashtags == ("#capivara",)


def test_quotes_the_narration_in_the_prompt(writer: PostWriter, model: FakeStructuredModel) -> None:
    writer.suggest("hoje ela viu vaga-lumes")

    assert model.received[-1].content == "Narração: hoje ela viu vaga-lumes"


def test_without_narration_the_prompt_says_so(
    writer: PostWriter, model: FakeStructuredModel
) -> None:
    writer.suggest("   ")

    assert model.received[-1].content == f"Narração: {NO_NARRATION}"


def test_a_reply_without_caption_fails_like_an_unreachable_model() -> None:
    writer = PostWriter(FakeStructuredModel({"hashtags": ["capivara"]}), "", POST_PROMPT)

    with pytest.raises(LanguageModelError):
        writer.suggest("hoje ela viu vaga-lumes")


def test_hashtags_that_are_not_text_are_ignored() -> None:
    model = FakeStructuredModel({"caption": "Oi!", "hashtags": ["capivara", 7, None]})

    post = PostWriter(model, "", POST_PROMPT).suggest("oi")

    assert post.hashtags == ("#capivara",)
