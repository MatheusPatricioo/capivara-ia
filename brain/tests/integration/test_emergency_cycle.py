"""The autonomous loop with an emergency in her world, using a fake language model."""

import time
from collections.abc import Sequence

import pytest

from src.application.autonomous_loop import AutonomousLoop
from src.application.conversation import Conversation
from src.application.emergency_inbox import EmergencyInbox
from src.application.emergency_voice import EmergencyVoice
from src.application.inner_voice import InnerVoice
from src.application.token_budget import HourlyTokenBudget
from src.domain.discovery import DiscoveryHeadline
from src.domain.emergency import Emergencies
from src.domain.language_model import ChatMessage, Role, ToolDefinition
from src.infrastructure.prompt_loader import load_prompt

FIRE_DESCRIPTION = "o canteiro de flores vermelhas, perto do lago, está pegando fogo"
NORMAL_INTERVAL_SECONDS = 60.0


class RecordingLanguageModel:
    """Answers with a fixed thought and keeps the inner voice of every cycle."""

    def __init__(self) -> None:
        self.inner_voices: list[str] = []

    def chat(
        self,
        messages: list[ChatMessage],
        tools: Sequence[ToolDefinition] = (),
    ) -> ChatMessage:
        self.inner_voices.append(messages[-1].content)
        return ChatMessage(Role.ASSISTANT, "Pensei um pouco.")


class EmptyCatalog:
    def latest_headlines(self, limit: int) -> list[DiscoveryHeadline]:
        return []


class FireAfterFirstCycle:
    """The world reports the fire while her first cycle is running."""

    def __init__(self, inbox: EmergencyInbox) -> None:
        self._inbox = inbox

    def __call__(self) -> None:
        self._inbox.start("flower_fire", FIRE_DESCRIPTION)


@pytest.fixture
def inbox() -> EmergencyInbox:
    return EmergencyInbox(Emergencies(), urgent_interval_seconds=0.05)


@pytest.fixture
def language_model() -> RecordingLanguageModel:
    return RecordingLanguageModel()


@pytest.fixture
def loop(inbox: EmergencyInbox, language_model: RecordingLanguageModel) -> AutonomousLoop:
    inner_voice = InnerVoice(
        invitation=load_prompt("autonomous_cycle"),
        catalog=EmptyCatalog(),
        memory_template=load_prompt("known_discoveries"),
        max_remembered_discoveries=5,
        emergencies=EmergencyVoice(inbox, load_prompt("emergency")).compose,
    )
    return AutonomousLoop(
        lambda: Conversation(language_model, "Você é uma capivara."),
        HourlyTokenBudget(10_000),
        inner_voice.compose,
        interval_seconds=NORMAL_INTERVAL_SECONDS,
        on_cycle_finished=FireAfterFirstCycle(inbox),
        sleep=inbox.wait,
    )


def test_a_fire_starts_her_next_cycle_without_the_usual_pause(loop: AutonomousLoop) -> None:
    started = time.monotonic()

    loop.run(cycles=2)

    assert time.monotonic() - started < NORMAL_INTERVAL_SECONDS / 10


def test_her_first_cycle_hears_of_no_emergency(
    loop: AutonomousLoop, language_model: RecordingLanguageModel
) -> None:
    loop.run(cycles=2)

    assert "URGENTE" not in language_model.inner_voices[0]


def test_the_fire_closes_her_inner_voice_in_the_next_cycle(
    loop: AutonomousLoop, language_model: RecordingLanguageModel
) -> None:
    loop.run(cycles=2)

    last_part = language_model.inner_voices[1].split("\n\n")[-1]
    assert last_part.startswith("(URGENTE!")
    assert f"- {FIRE_DESCRIPTION}" in last_part


def test_cycles_follow_each_other_quickly_while_the_fire_goes_on(
    loop: AutonomousLoop, language_model: RecordingLanguageModel
) -> None:
    started = time.monotonic()

    loop.run(cycles=4)

    assert time.monotonic() - started < NORMAL_INTERVAL_SECONDS / 10
    assert all("URGENTE" in inner_voice for inner_voice in language_model.inner_voices[1:])


def test_a_spent_token_budget_holds_back_even_the_emergency_cycles(
    inbox: EmergencyInbox, language_model: RecordingLanguageModel
) -> None:
    spent_budget = HourlyTokenBudget(10_000)
    spent_budget.record(10_000)
    inbox.start("flower_fire", FIRE_DESCRIPTION)
    inner_voice = InnerVoice(
        invitation=load_prompt("autonomous_cycle"),
        catalog=EmptyCatalog(),
        memory_template=load_prompt("known_discoveries"),
        max_remembered_discoveries=5,
        emergencies=EmergencyVoice(inbox, load_prompt("emergency")).compose,
    )
    loop = AutonomousLoop(
        lambda: Conversation(language_model, "Você é uma capivara."),
        spent_budget,
        inner_voice.compose,
        interval_seconds=NORMAL_INTERVAL_SECONDS,
        sleep=inbox.wait,
    )

    loop.run(cycles=5)

    assert language_model.inner_voices == []
