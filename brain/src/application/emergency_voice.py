import time
from collections.abc import Callable

from src.application.emergency_inbox import EmergencyInbox

EMERGENCIES_PLACEHOLDER = "{emergencies}"
SECONDS_PER_MINUTE = 60


class EmergencyVoice:
    """What is urgent in her world right now, for the end of her inner voice (the part the
    model follows best), so it comes before anything else she would choose to do.

    Says nothing while nothing urgent happens. Each emergency says how long ago it began,
    so a fire she has not solved yet feels more pressing cycle after cycle.
    """

    def __init__(
        self,
        inbox: EmergencyInbox,
        template: str,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._inbox = inbox
        self._template = template
        self._clock = clock

    def compose(self) -> str:
        emergencies = self._inbox.active()
        if not emergencies:
            return ""
        now = self._clock()
        lines = "\n".join(
            f"- {emergency.description} (começou há {elapsed_words(now - emergency.started_at)})"
            for emergency in emergencies
        )
        return self._template.replace(EMERGENCIES_PLACEHOLDER, lines)


def elapsed_words(seconds: float) -> str:
    """'poucos segundos', '40 segundos', '1 minuto' or '3 minutos'."""
    whole_seconds = int(seconds)
    if whole_seconds < 10:
        return "poucos segundos"
    if whole_seconds < SECONDS_PER_MINUTE:
        return f"{whole_seconds} segundos"
    minutes = whole_seconds // SECONDS_PER_MINUTE
    return "1 minuto" if minutes == 1 else f"{minutes} minutos"
