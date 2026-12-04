import logging
from collections.abc import Callable

from src.domain.speech import VoiceMode
from src.infrastructure.society_event_message import SocietyEventMessage
from src.infrastructure.world_messages import (
    ConversationEndedMessage,
    CreatorSaidMessage,
    CreatorTalkingMessage,
    EmergencyEndedMessage,
    EmergencyStartedMessage,
    LetterOpenedMessage,
    LetterRepliedMessage,
    NoticedMessage,
    VoiceModeMessage,
    WorldEvent,
    WorldInventoryMessage,
)

logger = logging.getLogger(__name__)


class WorldEventRouter:
    """Hands each event from the world to whoever handles that kind of event.

    The mailbox handler is registered after the world server exists, because the mailbox
    shows itself through that same server: someone has to come first.
    """

    def __init__(self, on_noticed: Callable[[NoticedMessage], None]) -> None:
        self._on_noticed = on_noticed
        self._on_letter_opened: Callable[[str], None] | None = None
        self._on_letter_replied: Callable[[str, str], None] | None = None
        self._on_creator_said: Callable[[str], None] | None = None
        self._on_voice_mode: Callable[[VoiceMode], None] | None = None
        self._on_creator_talking: Callable[[bool], None] | None = None
        self._on_conversation_ended: Callable[[], None] | None = None
        self._on_inventory: Callable[[WorldInventoryMessage], None] | None = None
        self._on_emergency_started: Callable[[str, str], None] | None = None
        self._on_emergency_ended: Callable[[str, int, int], None] | None = None

    def when_inventory_received(self, handler: Callable[[WorldInventoryMessage], None]) -> None:
        """The handler gets every thing in the world and the needs each one meets."""
        self._on_inventory = handler

    def when_letter_opened(self, handler: Callable[[str], None]) -> None:
        self._on_letter_opened = handler

    def when_letter_replied(self, handler: Callable[[str, str], None]) -> None:
        """The handler gets the file name of the letter and the text of the reply."""
        self._on_letter_replied = handler

    def when_creator_said(self, handler: Callable[[str], None]) -> None:
        """The handler gets what her creator typed to her in the world."""
        self._on_creator_said = handler

    def when_voice_mode_changed(self, handler: Callable[[VoiceMode], None]) -> None:
        self._on_voice_mode = handler

    def when_creator_talking(self, handler: Callable[[bool], None]) -> None:
        """The handler gets True when he starts talking out loud and False when he stops."""
        self._on_creator_talking = handler

    def when_conversation_ended(self, handler: Callable[[], None]) -> None:
        self._on_conversation_ended = handler

    def when_emergency_started(self, handler: Callable[[str, str], None]) -> None:
        """The handler gets the kind of emergency and its description."""
        self._on_emergency_started = handler

    def when_emergency_ended(self, handler: Callable[[str, int, int], None]) -> None:
        """The handler gets the kind, how many things were lost and how many were at stake."""
        self._on_emergency_ended = handler

    def route(self, event: WorldEvent) -> None:
        match event:
            case NoticedMessage():
                self._on_noticed(event)
            case WorldInventoryMessage():
                self._inventory_received(event)
            case LetterOpenedMessage():
                self._letter_opened(event.letter)
            case LetterRepliedMessage():
                self._letter_replied(event.letter, event.text)
            case CreatorSaidMessage():
                self._creator_said(event.text)
            case VoiceModeMessage():
                self._voice_mode_changed(event.mode)
            case CreatorTalkingMessage():
                self._creator_talking(event.talking)
            case ConversationEndedMessage():
                self._conversation_ended()
            case SocietyEventMessage():
                logger.warning(
                    "A garden society event reached the capybara's brain; the society runs "
                    "apart (python -m src.run_society_world): %s",
                    event.event_id,
                )
            case EmergencyStartedMessage():
                self._emergency_started(event)
            case EmergencyEndedMessage():
                self._emergency_ended(event)

    def _inventory_received(self, inventory: WorldInventoryMessage) -> None:
        if self._on_inventory is None:
            logger.warning("The world sent its inventory, but nobody keeps it")
            return
        self._on_inventory(inventory)

    def _letter_opened(self, file_name: str) -> None:
        if self._on_letter_opened is None:
            logger.warning("A letter was opened, but there is no mailbox: %s", file_name)
            return
        self._on_letter_opened(file_name)

    def _letter_replied(self, file_name: str, text: str) -> None:
        if self._on_letter_replied is None:
            logger.warning("A letter was answered, but there is no mailbox: %s", file_name)
            return
        self._on_letter_replied(file_name, text)

    def _creator_said(self, text: str) -> None:
        if self._on_creator_said is None:
            logger.warning("Her creator talked to her, but nobody is listening: %.80s", text)
            return
        self._on_creator_said(text)

    def _voice_mode_changed(self, mode: VoiceMode) -> None:
        if self._on_voice_mode is None:
            logger.warning("Her voice was switched to %s, but nobody uses it", mode)
            return
        self._on_voice_mode(mode)

    def _creator_talking(self, talking: bool) -> None:
        if self._on_creator_talking is None:
            logger.warning("Her creator talked out loud, but she has no ears (voice extra?)")
            return
        self._on_creator_talking(talking)

    def _conversation_ended(self) -> None:
        if self._on_conversation_ended is None:
            logger.warning("Her creator ended a conversation, but nobody was talking with him")
            return
        self._on_conversation_ended()

    def _emergency_started(self, event: EmergencyStartedMessage) -> None:
        if self._on_emergency_started is None:
            logger.warning("An emergency started, but nobody handles it: %s", event.kind)
            return
        self._on_emergency_started(event.kind, event.description)

    def _emergency_ended(self, event: EmergencyEndedMessage) -> None:
        if self._on_emergency_ended is None:
            logger.warning("An emergency ended, but nobody handles it: %s", event.kind)
            return
        self._on_emergency_ended(event.kind, event.lost, event.at_stake)
