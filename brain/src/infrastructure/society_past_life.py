"""The mother's past in the older brain, read-only: her saved discoveries and drawings as a
tool found by words (no model, no GPU), and her last feelings as one memory to start with.
The society's own emotional state stays the only one it changes; nothing goes back."""

import logging
from pathlib import Path

from src.application.feelings_narrator import EMOTION_WORDS
from src.domain.discovery import DiscoveryStorageError
from src.domain.feelings.emotional_memory import EmotionalMemoryError
from src.domain.society.past_life import best_matches
from src.infrastructure.json_emotional_memory import JsonEmotionalMemory
from src.infrastructure.markdown_discovery_repository import MarkdownDiscoveryRepository
from src.infrastructure.saved_files_reader import SavedFileError, SavedFilesReader

logger = logging.getLogger(__name__)

SCAN_LIMIT = 200
"""The newest discoveries she looks through; older ones are left out."""
FELT = 0.3
"""Emotions weaker than this were not worth remembering."""
CALM = "tranquila"


class OldBrainPastLife:
    def __init__(self, discoveries_dir: Path) -> None:
        self._discoveries = MarkdownDiscoveryRepository(discoveries_dir)
        self._files = SavedFilesReader(discoveries_dir)

    def recall(self, cue: str, limit: int) -> list[str]:
        try:
            lived = [
                f"no cerebro antigo pesquisei {h.title} ({h.topic})"
                for h in self._discoveries.latest_headlines(SCAN_LIMIT)
            ] + [f"no cerebro antigo desenhei {d.title}" for d in self._files.drawings()]
        except (OSError, SavedFileError, DiscoveryStorageError) as error:
            logger.warning("could not read the older brain's discoveries: %s", error)
            return []
        return best_matches(cue, lived, limit)


def old_feelings(feelings_file: Path) -> str | None:
    """How she last felt in the older brain, in one sentence, or None without the file."""
    try:
        snapshot = JsonEmotionalMemory(feelings_file).load()
    except EmotionalMemoryError as error:
        logger.warning("could not read the older brain's feelings: %s", error)
        return None
    if snapshot is None:
        return None
    felt = [EMOTION_WORDS[e] for e, _ in snapshot.emotions.strongest(2, FELT)] or [CALM]
    return f"no cerebro antigo eu andava {' e '.join(felt)}"
