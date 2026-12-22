"""Everything the society needs to wake up where it stopped: each agent's living profile
(beliefs, relations, goals, feelings, plan and the log of their changes), every memory,
the places, routes and whereabouts each agent knows, where everyone is, the simulated
clock, the loop's counters and its random state.

The audit trail is not part of it: that is a record of what happened, not a state.
"""

from dataclasses import dataclass, field

from src.domain.society.episode import Episode
from src.domain.society.profile import AgentProfile
from src.domain.society.sim_time import SimTime
from src.domain.society.spatial import SpatialMemory
from src.domain.society.world_rules import WorldState

RandomState = tuple[object, ...]
"""What random.Random.getstate() returns and setstate() takes back."""


@dataclass
class SocietySnapshot:
    profiles: list[AgentProfile]
    """By agent id."""
    episodes: list[Episode]
    """Grouped by owner (by agent id), each agent's in the order it lived them."""
    state: WorldState
    clock: SimTime
    next_step: int
    next_id: int
    random_state: RandomState
    spatial: list[SpatialMemory] = field(default_factory=list)
    """By owner's agent id."""
