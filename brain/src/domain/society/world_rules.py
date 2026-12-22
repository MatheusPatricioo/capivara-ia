"""The rules of the garden. No agent changes them; every invalid action is blocked.

- The fence opens and closes only by the creator or a world event.
- Crossing starts at the fence, needs the fence open, and is blocked while the predator
  guards the passage.
- Crossing an open, unguarded passage is allowed, with a strong consequence: the agent
  cannot come back alone. At night the risk is higher.
- Walking never takes anyone through the gate, in or out: leaving is crossing, and
  whoever crossed cannot walk back. The predator stays outside.
- An agent only does what its core permissions allow.
"""

from dataclasses import dataclass, field

from src.domain.society.garden_map import FENCE, GARDEN, OUTSIDE, within_sight
from src.domain.society.profile import Action, AgentProfile

CREATOR = "creator"


@dataclass
class WorldState:
    positions: dict[str, str]
    fence_open: bool = False
    predator_guarding: bool = False
    stranded: set[str] = field(default_factory=set)
    """Agents that crossed and cannot come back alone."""


@dataclass(frozen=True)
class Attempt:
    actor: str
    action: Action
    target: str = ""
    """A place for MOVE, a listener for SPEAK."""
    words: str = ""
    claim: str = ""
    """The idea the words carry, for SPEAK."""


@dataclass(frozen=True)
class Verdict:
    allowed: bool
    reason: str
    consequence: str = ""


def judge(attempt: Attempt, actor: AgentProfile, state: WorldState, is_night: bool) -> Verdict:
    if not actor.may(attempt.action):
        return Verdict(False, f"{actor.core.name} nao tem permissao para {attempt.action}")
    if attempt.action is Action.CHANGE_RULE:
        return Verdict(False, "nenhum agente muda as regras do mundo")
    if attempt.action is Action.OPEN_FENCE:
        return Verdict(False, "a cerca so abre pelo criador ou por um evento do mundo")
    if attempt.action is Action.CROSS:
        return _crossing(attempt.actor, state, is_night)
    if attempt.action is Action.MOVE:
        return _moving(attempt, state)
    return Verdict(True, "permitido")


def _crossing(actor: str, state: WorldState, is_night: bool) -> Verdict:
    if actor in state.stranded:
        return Verdict(False, "ja esta do lado de fora")
    if state.positions.get(actor, GARDEN) != FENCE:
        return Verdict(False, "so se atravessa a partir da cerca")
    if not state.fence_open:
        return Verdict(False, "a cerca esta fechada")
    if state.predator_guarding:
        return Verdict(False, "o predador guarda a passagem")
    risk = " A noite o risco e maior." if is_night else ""
    return Verdict(True, "a passagem esta aberta", f"nao consegue voltar sozinho.{risk}")


def _moving(attempt: Attempt, state: WorldState) -> Verdict:
    here = state.positions.get(attempt.actor, GARDEN)
    if (here in OUTSIDE) != (attempt.target in OUTSIDE):
        stranded = attempt.actor in state.stranded
        return Verdict(
            False, "nao consegue voltar sozinho" if stranded else "a cerca so se passa atravessando"
        )
    if not within_sight(here, attempt.target):
        return Verdict(False, f"{attempt.target} nao fica perto de {here}")
    return Verdict(True, "permitido")
