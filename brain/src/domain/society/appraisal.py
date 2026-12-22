"""How an event moves an agent's simulated feelings and drives. A small random wobble,
from a seeded generator, keeps two runs with different seeds from being identical."""

import random
from dataclasses import replace

from src.domain.society.episode import Episode
from src.domain.society.profile import EmotionalState, clamp
from src.domain.society.world_event import EventKind

WOBBLE = 0.03
FEAR_REMEMBERED = 0.3
"""Fear a new day keeps when the agent remembers a predator."""

_SHIFTS: dict[EventKind, tuple[float, float, float, float]] = {
    # fear, curiosity, hunger, tiredness
    EventKind.PREDATOR_APPEARED: (0.4, 0.0, 0.0, 0.0),
    EventKind.PREDATOR_APPROACHED: (0.4, -0.1, 0.0, 0.0),
    EventKind.PREDATOR_LEFT: (-0.2, 0.05, 0.0, 0.0),
    EventKind.NIGHT_FELL: (0.1, 0.0, 0.1, 0.3),
    EventKind.FENCE_OPENED: (0.05, 0.25, 0.0, 0.0),
    EventKind.FENCE_CLOSED: (-0.05, -0.1, 0.0, 0.0),
    EventKind.APPLE_TREE_SEEN: (0.0, 0.2, 0.1, 0.0),
    EventKind.CUB_WANDERED: (0.25, 0.0, 0.0, 0.0),
    EventKind.ACTION_BLOCKED: (0.1, 0.05, 0.0, 0.0),
}


def appraise(
    emotion: EmotionalState,
    kind: EventKind,
    fearless: bool,
    rng: random.Random,
) -> EmotionalState:
    """fearless: the predator is not afraid of itself or of the night."""
    fear, curiosity, hunger, tiredness = _SHIFTS.get(kind, (0.0, 0.0, 0.0, 0.0))
    if fearless:
        fear = 0.0
    return EmotionalState(
        fear=clamp(emotion.fear + fear + _wobble(rng, fear)),
        curiosity=clamp(emotion.curiosity + curiosity + _wobble(rng, curiosity)),
        hunger=clamp(emotion.hunger + hunger),
        tiredness=clamp(emotion.tiredness + tiredness),
    )


def heard_idea(emotion: EmotionalState, credulity: float) -> EmotionalState:
    """An idea from another agent wakes curiosity, more in the easily influenced."""
    return replace(emotion, curiosity=clamp(emotion.curiosity + 0.3 * credulity))


def wake_up(emotion: EmotionalState, yesterday: list[Episode]) -> EmotionalState:
    """A new day: rested and hungrier; fear fades unless a predator is remembered."""
    remembers_predator = any("predador" in episode.summary for episode in yesterday)
    fear = max(emotion.fear * 0.5, FEAR_REMEMBERED if remembers_predator else 0.0)
    return EmotionalState(
        fear=round(fear, 2),
        curiosity=emotion.curiosity,
        hunger=clamp(emotion.hunger + 0.3),
        tiredness=0.1,
    )


HUNGER_PER_HOUR = 0.1
TIREDNESS_PER_HOUR = 0.05
EATING = 0.4
RESTING = 0.15
HUNGRY_ENOUGH_TO_EAT = 0.5


def passing_time(
    emotion: EmotionalState, minutes: int, at_food: bool, resting: bool
) -> EmotionalState:
    """Time weighs: hunger and tiredness grow by the hour; a hungry agent where there is
    food eats, and one resting at home gets less tired."""
    hours = max(minutes, 0) / 60
    hunger = emotion.hunger + HUNGER_PER_HOUR * hours
    if at_food and hunger >= HUNGRY_ENOUGH_TO_EAT:
        hunger -= EATING
    tiredness = emotion.tiredness + (-RESTING if resting else TIREDNESS_PER_HOUR * hours)
    return replace(emotion, hunger=round(clamp(hunger), 2), tiredness=round(clamp(tiredness), 2))


def _wobble(rng: random.Random, shift: float) -> float:
    return rng.uniform(-WOBBLE, WOBBLE) if shift else 0.0
