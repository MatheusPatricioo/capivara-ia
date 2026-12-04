from dataclasses import dataclass

# What she must know to solve each kind of emergency the world can report.
SKILLS_FOR_EMERGENCIES: dict[str, str] = {
    "flower_fire": "put_out_fire",
}


@dataclass(frozen=True)
class Emergency:
    """Something urgent in the capybara's world that she should try to solve, like her
    flower bed on fire. started_at is seconds from a steady clock."""

    kind: str
    description: str
    started_at: float


def skill_for(kind: str) -> str | None:
    """The skill that solves this kind of emergency, or None when nothing she can learn does."""
    return SKILLS_FOR_EMERGENCIES.get(kind)


class Emergencies:
    """The urgent things happening in her world right now.

    - The world reports when an emergency starts and when it ends.
    - A kind already happening is not started twice: the first report stays.

    Times are seconds from any steady clock; the caller passes them, so the rules stay pure.
    """

    def __init__(self) -> None:
        self._happening: dict[str, Emergency] = {}

    @property
    def active(self) -> tuple[Emergency, ...]:
        """What is happening, from the oldest to the newest."""
        return tuple(self._happening.values())

    def is_happening(self, kind: str) -> bool:
        return kind in self._happening

    def start(self, kind: str, description: str, now: float) -> bool:
        """Returns True when this emergency was not happening yet."""
        if kind in self._happening:
            return False
        self._happening[kind] = Emergency(kind, description, now)
        return True

    def end(self, kind: str) -> Emergency | None:
        """Returns the emergency that ended, or None when it was not happening."""
        return self._happening.pop(kind, None)
