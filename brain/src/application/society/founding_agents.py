"""The garden society as its sheets describe it: each agent's living profile, where it
starts, the places it already knows and what it already remembers.

Shared engine, separate identities: each one has its own core, goals, feelings and
relations, and its own memory. None of them starts knowing what the others lived.
"""

from collections.abc import Sequence
from dataclasses import replace

from src.application.society.social_loop import Society
from src.domain.society.episode import EpisodicMemory, MemorySource
from src.domain.society.profile import Action
from src.domain.society.sheet import AgentSheet, StartingMemory
from src.domain.society.world_rules import WorldState


def found_society(sheets: Sequence[AgentSheet]) -> Society:
    return Society.of(
        [sheet.profile() for sheet in sheets],
        WorldState({sheet.agent_id: sheet.start_place for sheet in sheets}),
        {s.agent_id: EpisodicMemory(s.agent_id, episodes=s.episodes()) for s in sheets},
        {sheet.agent_id: sheet.spatial_memory() for sheet in sheets},
    )


OLD_FEELINGS_IMPORTANCE = 0.4


def remembering_old_feelings(sheets: Sequence[AgentSheet], feelings: str) -> list[AgentSheet]:
    """Whoever may recall the older brain starts remembering how it last felt there: one
    memory from its past, not a second emotional state."""
    return [
        replace(
            s,
            starting_memories=(
                *s.starting_memories,
                StartingMemory(
                    feelings, s.start_place, OLD_FEELINGS_IMPORTANCE, MemorySource.HISTORY
                ),
            ),
        )
        if Action.RECALL_PAST in s.permissions
        else s
        for s in sheets
    ]
