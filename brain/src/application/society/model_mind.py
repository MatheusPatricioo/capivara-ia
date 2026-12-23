"""A local language model in two places of the mind, behind the same ports as the rules:

- ModelChooser: of the reactions an animal can carry out now, the one that fits who it is.
- ModelReflector: the conclusion it draws from its memories, worded as a hypothesis.

The rules still build every option and judge every action, and the loop still marks a
reflection as a weak hypothesis. On any failure or answer out of shape the rules answer
instead, so the world never breaks with the model. Its answers come forced into a JSON
shape (Ollama's structured output): only one of the options can be picked.
"""

import logging
from typing import Final

from src.application.society.ports import Moment, Reflector
from src.domain.language_model import (
    ChatMessage,
    LanguageModelError,
    Role,
    StructuredLanguageModel,
)
from src.domain.society.episode import Recalled
from src.domain.society.profile import AgentProfile

logger = logging.getLogger(__name__)

CHOICE: Final = "reacao"
HYPOTHESIS: Final = "hipotese"
MAX_HYPOTHESIS: Final = 160
"""Characters: a short thought, not a story."""
MAYBE: Final = "Talvez"
MEMORIES_SHOWN: Final = 5
SYSTEM: Final = (
    "Voce pensa por um animal de um jardim simulado. Use so o que esta na ficha e nas "
    "lembrancas dele; nao invente fatos nem lugares. Responda em portugues."
)


class ModelChooser:
    def __init__(self, model: StructuredLanguageModel) -> None:
        self._model = model

    def choose(self, moment: Moment, options: list[str]) -> int:
        schema = _one_field(CHOICE, {"type": "string", "enum": options})
        prompt = (
            f"{_who(moment.profile)}\n"
            f"Agora: {moment.event.description} ({moment.now.label()}).\n"
            f"{_memories(moment.recalled)}\n"
            "Qual destas reacoes combina mais com quem ele e agora?\n"
            + "\n".join(f"- {option}" for option in options)
        )
        picked = _ask(self._model, prompt, schema, CHOICE)
        return options.index(picked) if picked in options else 0


class ModelReflector:
    def __init__(self, model: StructuredLanguageModel, rules: Reflector) -> None:
        self._model = model
        self._rules = rules

    def should_reflect(self, profile: AgentProfile, recalled: list[Recalled]) -> bool:
        return self._rules.should_reflect(profile, recalled)

    def hypothesis(self, profile: AgentProfile, recalled: list[Recalled]) -> str | None:
        schema = _one_field(HYPOTHESIS, {"type": "string", "maxLength": MAX_HYPOTHESIS})
        prompt = (
            f"{_who(profile)}\n{_memories(recalled)}\n"
            f"Que conclusao ele tira dessas lembrancas? Uma frase curta, comecando com "
            f"'{MAYBE}', so a partir delas."
        )
        # Models often open with list marks ("- Talvez", "#Talvez"): only the words count.
        text = _ask(self._model, prompt, schema, HYPOTHESIS).strip().lstrip("-#*• ").strip()
        if not text or len(text) > MAX_HYPOTHESIS:
            return self._rules.hypothesis(profile, recalled)
        return text if text.startswith(MAYBE) else f"{MAYBE} {text[0].lower()}{text[1:]}"


def _ask(model: StructuredLanguageModel, prompt: str, schema: dict[str, object], key: str) -> str:
    """The answer's one field, or "" when the model fails or answers out of shape."""
    messages = [ChatMessage(Role.SYSTEM, SYSTEM), ChatMessage(Role.USER, prompt)]
    try:
        answer = model.complete_json(messages, schema).data.get(key)
    except LanguageModelError as error:
        logger.warning("local model did not answer, the rules do: %s", error)
        return ""
    return answer if isinstance(answer, str) else ""


def _one_field(key: str, field: dict[str, object]) -> dict[str, object]:
    return {"type": "object", "properties": {key: field}, "required": [key]}


def _who(profile: AgentProfile) -> str:
    core, feel = profile.core, profile.emotion
    return (
        f"{core.name}, {core.species}, {core.role}. Jeito: {', '.join(core.traits)}. "
        f"Teme: {', '.join(core.fears) or '-'}. Quer: {', '.join(core.desires) or '-'}. "
        f"Sente: medo {feel.fear:.1f}, curiosidade {feel.curiosity:.1f}, "
        f"fome {feel.hunger:.1f}, cansaco {feel.tiredness:.1f}."
    )


def _memories(recalled: list[Recalled]) -> str:
    lines = [f"- {r.episode.summary}" for r in recalled[:MEMORIES_SHOWN]]
    return "Lembrancas:\n" + ("\n".join(lines) or "- nenhuma")
