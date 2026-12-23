"""The mother's past in the older brain, read-only.

- RagPastLife: her discoveries found by meaning and by words in the older brain's own
  PostgreSQL/pgvector memory (the same search the capybara uses), each with its sources.
- OldBrainPastLife: the discoveries folder read by words (no model, no GPU), what she falls
  back on when that database or the embedder does not answer.
- old_feelings: her last feelings, as one memory to start with.

The society's own emotional state stays the only one it changes; nothing goes back.
"""

import logging
from pathlib import Path

from src.application.feelings_narrator import EMOTION_WORDS
from src.application.society.ports import PastLife
from src.domain.discovery import DiscoveryStorageError
from src.domain.discovery_memory import DiscoveryMemory, DiscoveryMemoryError
from src.domain.feelings.emotional_memory import EmotionalMemoryError
from src.domain.society.past_life import PastFinding, best_matches
from src.infrastructure.json_emotional_memory import JsonEmotionalMemory
from src.infrastructure.markdown_discovery_repository import MarkdownDiscoveryRepository
from src.infrastructure.saved_files_reader import SavedFileError, SavedFilesReader

logger = logging.getLogger(__name__)

SCAN_LIMIT = 200
"""The newest discoveries she looks through; older ones are left out."""
FELT = 0.3
"""Emotions weaker than this were not worth remembering."""
CALM = "tranquila"


def researched(title: str, topic: str) -> str:
    return f"no cerebro antigo pesquisei {title} ({topic})"


class RagPastLife:
    """Only what is close enough to the cue comes back, the closest first; when the memory
    fails, the fallback answers instead, so the world never waits on it."""

    def __init__(self, memory: DiscoveryMemory, min_similarity: float, fallback: PastLife) -> None:
        self._memory = memory
        self._min_similarity = min_similarity
        self._fallback = fallback

    def recall(self, cue: str, limit: int) -> list[PastFinding]:
        try:
            remembered = self._memory.recall(cue, limit)
        except DiscoveryMemoryError as error:
            logger.warning("older brain's memory did not answer, reading its folder: %s", error)
            return self._fallback.recall(cue, limit)
        found = [
            PastFinding(researched(r.discovery.title, r.discovery.topic), r.discovery.sources)
            for r in remembered
            if r.similarity >= self._min_similarity
        ]
        logger.info("older brain asked %r: %d of %d close enough", cue, len(found), len(remembered))
        return found


class OldBrainPastLife:
    def __init__(self, discoveries_dir: Path) -> None:
        self._discoveries = MarkdownDiscoveryRepository(discoveries_dir)
        self._files = SavedFilesReader(discoveries_dir)

    def recall(self, cue: str, limit: int) -> list[PastFinding]:
        try:
            lived = [
                researched(h.title, h.topic) for h in self._discoveries.latest_headlines(SCAN_LIMIT)
            ] + [f"no cerebro antigo desenhei {d.title}" for d in self._files.drawings()]
        except (OSError, SavedFileError, DiscoveryStorageError) as error:
            logger.warning("could not read the older brain's discoveries: %s", error)
            return []
        return [PastFinding(text) for text in best_matches(cue, lived, limit)]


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
