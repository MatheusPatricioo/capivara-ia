"""What the mother lived in the older brain: each finding with where it came from, and a way
to find them by the words of a cue (no model, no GPU) when the older brain's database is away."""

import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class PastFinding:
    text: str
    """A short first-person sentence, as she remembers it."""
    sources: tuple[str, ...] = ()
    """Where the older brain learned it (links), so the audit log can show them."""


PAST_ORIGIN = "cerebro_antigo"
"""The origin of a belief she brought back from the older brain."""
MIN_WORD = 4
"""Shorter words ("a", "na", "o") match everything."""
STEM = 5
"""Two words match when they share this many first letters (predador, predadores)."""


def best_matches(cue: str, lived: list[str], limit: int) -> list[str]:
    """The lived sentences that share words with the cue, the most shared first; ties keep
    the order given (the newest first)."""
    wanted = _words(cue)
    scored = [(sum(_matches(w, _words(text)) for w in wanted), text) for text in lived]
    ranked = sorted((pair for pair in scored if pair[0] > 0), key=lambda pair: -pair[0])
    return [text for _, text in ranked[:limit]]


def _words(text: str) -> set[str]:
    plain = unicodedata.normalize("NFKD", text.lower()).encode("ascii", "ignore").decode()
    spaced = "".join(c if c.isalnum() else " " for c in plain)
    return {w for w in spaced.split() if len(w) >= MIN_WORD}


def _matches(word: str, words: set[str]) -> bool:
    return any(word[:STEM] == other[:STEM] for other in words)
