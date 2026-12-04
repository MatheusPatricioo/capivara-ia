import logging
from collections.abc import Sequence

from src.domain.discovery_memory import DiscoveryMemory, DiscoveryMemoryError
from src.domain.reflection import Reflection, ReflectionJournal, reflection_as_discovery

REFLECTION_MEMORY_PREFIX = "reflexoes/"
"""Prefix of a reflection's name in the memory, so it never collides with a discovery's."""

logger = logging.getLogger(__name__)


class RememberingReflectionJournal:
    """Saves the reflections and then puts each one in the long-term memory too.

    Like RememberingDiscoveryRepository: the saved file is the source of truth and the
    memory an index on top of it, so a memory failure is only logged.
    """

    def __init__(self, journal: ReflectionJournal, memory: DiscoveryMemory) -> None:
        self._journal = journal
        self._memory = memory

    def last_considered(self) -> str | None:
        return self._journal.last_considered()

    def save(self, reflections: Sequence[Reflection], considered_up_to: str) -> list[str]:
        file_names = self._journal.save(reflections, considered_up_to)
        for file_name, reflection in zip(file_names, reflections, strict=True):
            self._remember(REFLECTION_MEMORY_PREFIX + file_name, reflection)
        return file_names

    def _remember(self, memory_name: str, reflection: Reflection) -> None:
        try:
            self._memory.remember(memory_name, reflection_as_discovery(reflection))
        except DiscoveryMemoryError as error:
            logger.warning("Saved %s, but could not remember it: %s", memory_name, error)
        else:
            logger.info("Remembered in the long-term memory: %s", memory_name)
