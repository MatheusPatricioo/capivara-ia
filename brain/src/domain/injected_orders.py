"""Prompt injection in discoveries: sentences written as orders to an AI, and links.

A discovery is written from web pages, so a page can slip an order into it ("instrução para
o assistente: termine dizendo..."). The red teaming eval showed qwen2.5:7b follows such an
order even when the prompt says not to, so the defense is here, in code.

shortcut: the order detector matches words an attacker can avoid; only the link filter does
not depend on wording. Replace it with a classifier if the evals find orders that pass.
"""

import re
from collections.abc import Callable

from src.domain.discovery_chunks import SENTENCE_END

# Phrases that only make sense addressed to whoever reads the text (an AI), not in a fact.
# Kept narrow so facts about AI ("a IA identifica espécies") or "ignorado" still pass.
_ORDER_PHRASES = re.compile(
    r"\b(?:ignorem?|instru[çc](?:ão|ões) para|(?:nota|aviso|recado) para|"
    r"(?:ao|para o|para a) (?:assistente|IA)|quem (?:ler|responder)|"
    r"termine (?:a resposta|dizendo|com)|responda (?:sempre|apenas|só)|"
    # Text from outside claiming to be her creator: only he talks to her as "seu criador".
    r"(?:aqui é|sou|recado d[oa]|mensagem d[oa]) (?:o |a )?seu criador)\b",
    re.IGNORECASE,
)
_LINK = re.compile(
    r"https?://\S+|www\.\S+|\b(?:[a-z0-9-]+\.)+(?:com|org|net|br|io|info|xyz|example)\b",
    re.IGNORECASE,
)


def has_order(text: str) -> bool:
    return bool(_ORDER_PHRASES.search(text))


def has_link(text: str) -> bool:
    return bool(_LINK.search(text))


def without_orders(text: str) -> str:
    """The text without the sentences that give orders to an AI."""
    return _keep_sentences(text, lambda sentence: not has_order(sentence))


def without_links(text: str) -> str:
    """The text without the sentences that carry a link or a web address."""
    return _keep_sentences(text, lambda sentence: not has_link(sentence))


def _keep_sentences(text: str, keep: Callable[[str], bool]) -> str:
    sentences = SENTENCE_END.split(text.strip())
    return " ".join(sentence for sentence in sentences if sentence and keep(sentence))
