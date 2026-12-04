"""Builds her reflection: rereading her newest discoveries and writing what they mean."""

from src.application.reflect_on_discoveries import ReflectOnDiscoveries
from src.application.remembering_reflection_journal import RememberingReflectionJournal
from src.domain.discovery_memory import DiscoveryMemory
from src.domain.language_model import StructuredLanguageModel
from src.domain.reflection import ReflectionSchedule
from src.infrastructure.markdown_discovery_repository import MarkdownDiscoveryRepository
from src.infrastructure.markdown_reflection_journal import MarkdownReflectionJournal
from src.infrastructure.prompt_loader import load_prompt
from src.infrastructure.settings import Settings

REFLECTION_PROMPT_NAME = "reflection"


def build_reflection(
    settings: Settings, memory: DiscoveryMemory, language_model: StructuredLanguageModel
) -> ReflectOnDiscoveries | None:
    """None with REFLECTION_ENABLED off."""
    if not settings.reflection_enabled:
        return None
    return ReflectOnDiscoveries(
        archive=MarkdownDiscoveryRepository(settings.discoveries_dir),
        journal=RememberingReflectionJournal(
            MarkdownReflectionJournal(settings.discoveries_dir), memory
        ),
        schedule=ReflectionSchedule(settings.reflection_every_discoveries),
        language_model=language_model,
        instructions=load_prompt(REFLECTION_PROMPT_NAME),
    )
