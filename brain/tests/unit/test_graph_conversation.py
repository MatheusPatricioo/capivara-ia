"""The researcher's turn as a LangGraph graph: the same behavior as Conversation."""

from collections.abc import Sequence

import pytest

from src.application.conversation import StepLimitReachedError
from src.application.langgraph_flow import GraphConversation
from src.domain.language_model import (
    ChatMessage,
    LanguageModelError,
    Role,
    ToolCall,
    ToolDefinition,
)
from src.domain.tool import ToolError

SYSTEM_PROMPT = "You are a curious capybara."
QUESTION = "What do you want to research today?"
FINAL_ANSWER = "Capybaras swim well."
ECHO_CALL = ToolCall(name="echo", arguments={"text": "capybaras"})
REMINDER = "Remember to save what you learned."


class EchoTool:
    def __init__(self) -> None:
        self.received_arguments: list[dict[str, object]] = []

    @property
    def definition(self) -> ToolDefinition:
        return ToolDefinition(name="echo", description="Repeats the text.", parameters={})

    def run(self, arguments: dict[str, object]) -> str:
        self.received_arguments.append(arguments)
        return f"echo: {arguments['text']}"


class BrokenEchoTool(EchoTool):
    def run(self, arguments: dict[str, object]) -> str:
        raise ToolError("the echo is broken")


class ScriptedLanguageModel:
    """Gives the scripted replies in order and remembers every message list it got."""

    def __init__(self, replies: list[ChatMessage]) -> None:
        self._replies = iter(replies)
        self.received_messages: list[list[ChatMessage]] = []

    def chat(
        self, messages: list[ChatMessage], tools: Sequence[ToolDefinition] = ()
    ) -> ChatMessage:
        self.received_messages.append(messages)
        return next(self._replies)


class EndlessToolCallingLanguageModel:
    def chat(
        self, messages: list[ChatMessage], tools: Sequence[ToolDefinition] = ()
    ) -> ChatMessage:
        return asking_for_echo()


class OfflineLanguageModel:
    def chat(
        self, messages: list[ChatMessage], tools: Sequence[ToolDefinition] = ()
    ) -> ChatMessage:
        raise LanguageModelError("model is offline")


def asking_for_echo() -> ChatMessage:
    return ChatMessage(Role.ASSISTANT, "", tool_calls=(ECHO_CALL,))


def answering() -> ChatMessage:
    return ChatMessage(Role.ASSISTANT, FINAL_ANSWER)


@pytest.fixture
def echo_tool() -> EchoTool:
    return EchoTool()


@pytest.fixture
def language_model() -> ScriptedLanguageModel:
    return ScriptedLanguageModel([asking_for_echo(), answering()])


@pytest.fixture
def conversation(language_model: ScriptedLanguageModel, echo_tool: EchoTool) -> GraphConversation:
    return GraphConversation(
        language_model, SYSTEM_PROMPT, tools=[echo_tool], tool_result_reminder=REMINDER
    )


def test_returns_the_model_reply_when_no_tool_is_needed() -> None:
    conversation = GraphConversation(ScriptedLanguageModel([answering()]), SYSTEM_PROMPT)

    assert conversation.send(QUESTION) == FINAL_ANSWER


def test_runs_the_requested_tool_with_the_model_arguments(
    conversation: GraphConversation, echo_tool: EchoTool
) -> None:
    conversation.send(QUESTION)

    assert echo_tool.received_arguments == [ECHO_CALL.arguments]


def test_returns_the_answer_given_after_the_tool(conversation: GraphConversation) -> None:
    assert conversation.send(QUESTION) == FINAL_ANSWER


def test_sends_the_tool_result_and_the_reminder_back_to_the_model(
    conversation: GraphConversation, language_model: ScriptedLanguageModel
) -> None:
    conversation.send(QUESTION)

    tool_result = language_model.received_messages[1][-1]
    assert tool_result == ChatMessage(Role.TOOL, f"echo: capybaras\n\n{REMINDER}", tool_name="echo")


def test_a_failing_tool_goes_back_to_the_model_as_an_error(
    language_model: ScriptedLanguageModel,
) -> None:
    conversation = GraphConversation(language_model, SYSTEM_PROMPT, tools=[BrokenEchoTool()])

    conversation.send(QUESTION)

    assert language_model.received_messages[1][-1].content == "Error: the echo is broken"


def test_history_keeps_the_whole_turn(conversation: GraphConversation) -> None:
    conversation.send(QUESTION)

    assert [message.role for message in conversation.history] == [
        Role.SYSTEM,
        Role.USER,
        Role.ASSISTANT,
        Role.TOOL,
        Role.ASSISTANT,
    ]


def test_raises_when_the_step_limit_is_reached(echo_tool: EchoTool) -> None:
    conversation = GraphConversation(
        EndlessToolCallingLanguageModel(), SYSTEM_PROMPT, tools=[echo_tool], max_steps=3
    )

    with pytest.raises(StepLimitReachedError):
        conversation.send(QUESTION)


def test_runs_the_tools_of_the_last_step_before_giving_up(echo_tool: EchoTool) -> None:
    conversation = GraphConversation(
        EndlessToolCallingLanguageModel(), SYSTEM_PROMPT, tools=[echo_tool], max_steps=3
    )

    with pytest.raises(StepLimitReachedError):
        conversation.send(QUESTION)

    assert len(echo_tool.received_arguments) == 3


def test_waits_before_every_call_to_the_model(
    language_model: ScriptedLanguageModel, echo_tool: EchoTool
) -> None:
    waits: list[str] = []
    conversation = GraphConversation(
        language_model,
        SYSTEM_PROMPT,
        tools=[echo_tool],
        before_step=lambda: waits.append("waited"),
    )

    conversation.send(QUESTION)

    assert waits == ["waited", "waited"]


def test_a_model_error_reaches_the_caller() -> None:
    conversation = GraphConversation(OfflineLanguageModel(), SYSTEM_PROMPT)

    with pytest.raises(LanguageModelError, match="model is offline"):
        conversation.send(QUESTION)
