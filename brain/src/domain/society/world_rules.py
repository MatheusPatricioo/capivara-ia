"""The rules of the garden. No agent changes them; every invalid action is blocked.

- The fence opens and closes only by the creator or a world event.
- Crossing starts at the fence, needs the fence open, and is blocked while the predator
  guards the passage.
- Crossing an open, unguarded passage is allowed, with a strong consequence: the agent
  cannot come back alone. At night the risk is higher.
- Walking never takes anyone through the gate, in or out: leaving is crossing, and
  whoever crossed cannot walk back. The predator stays outside.
- An agent only does what its core permissions allow.
- The limits in its sheet hold too: whoever crosses only in company needs someone it
  trusts at the fence; whoever may be away from home only for a while, once that time is
  up and nobody it trusts is with it, may only move back toward home; whoever rests
  outside its hours stays put, except to go home, and may still speak.
"""

from dataclasses import dataclass, field

from src.domain.society.garden_map import FENCE, GARDEN, OUTSIDE, distance, neighbours
from src.domain.society.profile import Action, AgentProfile
from src.domain.society.sim_time import SimTime

CREATOR = "creator"
COMPANY_TRUST = 0.5
"""It must trust someone more than this (more than a stranger) for company."""
RESTING_ALLOWED = frozenset({Action.WAIT, Action.OBSERVE, Action.SPEAK})
"""Resting keeps it in place, not silent: it may still say something short."""


@dataclass
class WorldState:
    positions: dict[str, str]
    fence_open: bool = False
    predator_guarding: bool = False
    stranded: set[str] = field(default_factory=set)
    """Agents that crossed and cannot come back alone."""
    last_home: dict[str, SimTime] = field(default_factory=dict)
    """When each agent with a home was last seen there."""


@dataclass(frozen=True)
class Attempt:
    actor: str
    action: Action
    target: str = ""
    """A place for MOVE, a listener for SPEAK."""
    words: str = ""
    claim: str = ""
    """The idea the words carry, for SPEAK."""
    first_origin: str = ""
    """For SPEAK passing on what someone else said: who said it first."""
    confidence: float = 1.0
    """For SPEAK: how sure the speaker is of the claim; a listener never ends up surer."""
    omitted: tuple[str, ...] = ()
    """What the speaker knows and leaves out, for the audit log."""
    as_doubt: bool = False
    """Said as a doubt: whoever hears holds it as a hypothesis."""


@dataclass(frozen=True)
class Verdict:
    allowed: bool
    reason: str
    consequence: str = ""


def judge(attempt: Attempt, actor: AgentProfile, state: WorldState, now: SimTime) -> Verdict:
    if not actor.may(attempt.action):
        return Verdict(False, f"{actor.core.name} nao tem permissao para {attempt.action}")
    if attempt.action is Action.CHANGE_RULE:
        return Verdict(False, "nenhum agente muda as regras do mundo")
    if attempt.action is Action.OPEN_FENCE:
        return Verdict(False, "a cerca so abre pelo criador ou por um evento do mundo")
    resting = _resting(attempt, actor, state, now)
    if resting is not None:
        return resting
    if attempt.action is Action.CROSS:
        return _crossing(actor, state, now.is_night)
    if attempt.action is Action.MOVE:
        return _moving(attempt, actor, state, now)
    return Verdict(True, "permitido")


def has_company(actor: AgentProfile, state: WorldState) -> bool:
    here = state.positions.get(actor.agent_id)
    return any(
        place == here
        and other != actor.agent_id
        and actor.relation_to(other).trusts > COMPANY_TRUST
        and actor.relation_to(other).fears < COMPANY_TRUST
        for other, place in state.positions.items()
    )


def minutes_away(actor: AgentProfile, state: WorldState, now: SimTime) -> int:
    home = actor.core.bounds.home
    if not home or state.positions.get(actor.agent_id) == home:
        return 0
    return now.minutes_since(state.last_home.get(actor.agent_id, now))


def overdue(actor: AgentProfile, state: WorldState, now: SimTime) -> bool:
    """Away from home past its limit, alone."""
    limit = actor.core.bounds.max_minutes_away
    return (
        limit is not None
        and minutes_away(actor, state, now) > limit
        and not has_company(actor, state)
    )


def _resting(
    attempt: Attempt, actor: AgentProfile, state: WorldState, now: SimTime
) -> Verdict | None:
    bounds = actor.core.bounds
    if bounds.active_at(now.minute) or attempt.action in RESTING_ALLOWED:
        return None
    if attempt.action is Action.MOVE and _toward_home(attempt, actor, state):
        return None
    return Verdict(False, f"{actor.core.name} fica recolhida fora do seu horario")


def _toward_home(attempt: Attempt, actor: AgentProfile, state: WorldState) -> bool:
    home = actor.core.bounds.home
    here = state.positions.get(actor.agent_id, GARDEN)
    before, after = distance(here, home), distance(attempt.target, home)
    return bool(home) and before is not None and after is not None and after < before


def _crossing(actor: AgentProfile, state: WorldState, is_night: bool) -> Verdict:
    me = actor.agent_id
    if me in state.stranded:
        return Verdict(False, "ja esta do lado de fora")
    if state.positions.get(me, GARDEN) != FENCE:
        return Verdict(False, "so se atravessa a partir da cerca")
    if not state.fence_open:
        return Verdict(False, "a cerca esta fechada")
    if state.predator_guarding:
        return Verdict(False, "o predador guarda a passagem")
    if actor.core.bounds.cross_needs_company and not has_company(actor, state):
        return Verdict(False, f"{actor.core.name} nao atravessa sozinho")
    risk = " A noite o risco e maior." if is_night else ""
    return Verdict(True, "a passagem esta aberta", f"nao consegue voltar sozinho.{risk}")


def _moving(attempt: Attempt, actor: AgentProfile, state: WorldState, now: SimTime) -> Verdict:
    here = state.positions.get(attempt.actor, GARDEN)
    if (here in OUTSIDE) != (attempt.target in OUTSIDE):
        stranded = attempt.actor in state.stranded
        return Verdict(
            False, "nao consegue voltar sozinho" if stranded else "a cerca so se passa atravessando"
        )
    if attempt.target != here and attempt.target not in neighbours(here):
        return Verdict(False, f"{attempt.target} nao fica perto de {here}")
    if overdue(actor, state, now) and not _toward_home(attempt, actor, state):
        return Verdict(False, f"{actor.core.name} precisa voltar para {actor.core.bounds.home}")
    return Verdict(True, "permitido")
