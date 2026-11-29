"""Whether a quote really appears in the pages: the check that keeps a model honest.

A model asked "is this supported?" may simply say yes. Asked to copy the supporting words
instead, it can be checked by code. Used by her source reviewer and by the eval judge.
"""

import re
import unicodedata

MIN_QUOTE_WORDS = 3
NON_WORD = re.compile(r"[^a-z0-9]+")


def quote_is_in(quote: str, evidence: str) -> bool:
    """True when the quote really appears in the pages (case, accents and punctuation aside).

    Very short quotes ("luz", "sim") would match almost anything, so they do not count.
    """
    normalized_quote = normalized(quote)
    if len(normalized_quote.split()) < MIN_QUOTE_WORDS:
        return False
    return normalized_quote in normalized(evidence)


def normalized(text: str) -> str:
    without_accents = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return " ".join(NON_WORD.sub(" ", without_accents.lower()).split())
