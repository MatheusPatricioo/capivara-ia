"""When the clip really started on screen, from the clock ffplay prints while it plays.

ffplay writes a status line many times a second, like "   1.23 A-V:  0.001 fd=   0 ...":
the first number is where the video is, in seconds. A line read at wall time W saying 1.23
means the video started at W - 1.23. Reading the line always takes a little time, so every
estimate is a bit late: the smallest one is the closest to the truth.
"""

import re
from dataclasses import dataclass

STATUS_LINE = re.compile(r"^\s*(\d+\.\d+)\s+(?:A-V|M-V|M-A):")


@dataclass(frozen=True)
class ClockReading:
    """At wall_seconds (time.monotonic) the video was at clip_seconds."""

    wall_seconds: float
    clip_seconds: float


def parse_clip_seconds(status_line: str) -> float | None:
    """Where the video is, in seconds, or None for any other line (and for "nan")."""
    match = STATUS_LINE.match(status_line)
    return float(match.group(1)) if match is not None else None


def playback_started_at(readings: list[ClockReading]) -> float | None:
    """The wall time the video started, or None without a single reading."""
    if not readings:
        return None
    return min(reading.wall_seconds - reading.clip_seconds for reading in readings)
