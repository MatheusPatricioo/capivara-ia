"""What happens in the garden, as structured events the world (Godot) reports."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum

from src.domain.society.sim_time import SimTime


class EventKind(StrEnum):
    ENTERED_AREA = "entered_area"
    LEFT_AREA = "left_area"
    SAW_AGENT = "saw_agent"
    HEARD_SPEECH = "heard_speech"
    FENCE_OPENED = "fence_opened"
    FENCE_CLOSED = "fence_closed"
    APPLE_TREE_SEEN = "apple_tree_seen"
    PREDATOR_APPEARED = "predator_appeared"
    PREDATOR_APPROACHED = "predator_approached"
    PREDATOR_LEFT = "predator_left"
    CUB_WANDERED = "cub_wandered"
    DAY_STARTED = "day_started"
    NIGHT_FELL = "night_fell"
    NEW_OBJECT = "new_object"
    CROSSING_ATTEMPT = "crossing_attempt"
    ACTION_BLOCKED = "action_blocked"
    TICK = "tick"
    """Time passing, sent by the world every so often: each agent may act on its own."""


@dataclass(frozen=True)
class WorldEvent:
    event_id: str
    kind: EventKind
    origin: str
    """Who or what caused it: an agent id, "creator" or "world"."""
    place: str
    at: SimTime
    description: str
    target: str = ""
    audit: Mapping[str, str] = field(default_factory=dict)
    """Raw data kept for the audit log (e.g. what Godot sent)."""
