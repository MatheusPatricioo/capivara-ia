"""Simulated time of the garden: numbered days split into minutes, with parts of the day."""

from dataclasses import dataclass
from enum import StrEnum

MINUTES_PER_DAY = 24 * 60
AFTERNOON_START = 12 * 60
EVENING_START = 18 * 60
MORNING_START = 6 * 60


class PartOfDay(StrEnum):
    MORNING = "manha"
    AFTERNOON = "tarde"
    NIGHT = "noite"


@dataclass(frozen=True, order=True)
class SimTime:
    """A moment in the simulation: day 1 at 06:00 is SimTime(1, 360)."""

    day: int
    minute: int

    @property
    def part_of_day(self) -> PartOfDay:
        if MORNING_START <= self.minute < AFTERNOON_START:
            return PartOfDay.MORNING
        if AFTERNOON_START <= self.minute < EVENING_START:
            return PartOfDay.AFTERNOON
        return PartOfDay.NIGHT

    @property
    def is_night(self) -> bool:
        return self.part_of_day is PartOfDay.NIGHT

    def minutes_since(self, earlier: "SimTime") -> int:
        return (self.day - earlier.day) * MINUTES_PER_DAY + self.minute - earlier.minute

    def later(self, minutes: int) -> "SimTime":
        total = self.day * MINUTES_PER_DAY + self.minute + minutes
        return SimTime(total // MINUTES_PER_DAY, total % MINUTES_PER_DAY)

    def label(self) -> str:
        return f"dia {self.day}, {self.minute // 60:02d}:{self.minute % 60:02d}"
