"""Reaction to an event: what an agent does about what just happened.

The initial vocabulary (manter, conversar, observar, fugir, proteger, investigar, mudar de
rota) is only a starting point: a sheet may pick from it and add its own reactions as data,
and an agent only gets the reactions whose action it is permitted. The situation an event
puts an agent in is read here, from its own sheet, feelings and spatial memory; the
reaction that fits it best is chosen by priority. The world still judges the action.
"""

from dataclasses import dataclass

from src.domain.society.garden_map import has_food, within_sight
from src.domain.society.profile import Action, AgentProfile, Reaction
from src.domain.society.sim_time import SimTime
from src.domain.society.spatial import SpatialMemory
from src.domain.society.world_event import EventKind, WorldEvent
from src.domain.society.world_rules import WorldState, overdue

THREAT_FEAR = 0.3
"""How much it must fear whoever caused an event for the event to be a threat."""
PROTECTS = 0.5
CURIOUS = 0.6
DANGER = frozenset({EventKind.PREDATOR_APPEARED, EventKind.PREDATOR_APPROACHED})
NEWS = frozenset(
    {
        EventKind.NEW_OBJECT,
        EventKind.APPLE_TREE_SEEN,
        EventKind.FENCE_OPENED,
        EventKind.ENTERED_AREA,
    }
)
SITUATIONS = frozenset(
    {
        "ameaca",
        "protegido_em_perigo",
        "novidade",
        "companhia",
        "fora_do_limite",
        "fome",
        "cansaco",
        "sem_novidade",
        "sempre",
        "alerta_em_repouso",
    }
)
DRIVES = frozenset({"fome", "cansaco", "fora_do_limite"})
"""Situations that come from the agent's own body and limits, not from an event."""
HUNGRY = 0.7
TIRED = 0.7
TARGETS = frozenset(
    {"aqui", "lugar_do_evento", "longe", "protegido", "casa", "comida", "quem_esta_aqui"}
)

INITIAL_VOCABULARY: tuple[Reaction, ...] = (
    Reaction("avisar", Action.SPEAK, "protegido", ("alerta_em_repouso",), 0),
    Reaction("mudar de rota", Action.MOVE, "casa", ("fora_do_limite",), 0),
    Reaction("proteger", Action.MOVE, "protegido", ("protegido_em_perigo",), 1),
    Reaction("fugir", Action.MOVE, "longe", ("ameaca",), 2),
    Reaction("investigar", Action.MOVE, "lugar_do_evento", ("novidade",), 3),
    Reaction("mudar de rota", Action.MOVE, "comida", ("fome",), 3),
    Reaction("mudar de rota", Action.MOVE, "casa", ("cansaco",), 3),
    Reaction("conversar", Action.SPEAK, "quem_esta_aqui", ("companhia",), 4),
    Reaction("manter", Action.WAIT, "aqui", ("sem_novidade",), 5),
    Reaction("observar", Action.OBSERVE, "aqui", ("sempre",), 6),
)


@dataclass(frozen=True)
class Situation:
    names: frozenset[str]
    protected: str = ""
    """Whom it protects that is near the danger, for proteger."""
    company: str = ""
    """Someone here it could talk to, for conversar."""


def read_situation(
    profile: AgentProfile,
    event: WorldEvent,
    state: WorldState,
    spatial: SpatialMemory,
    now: SimTime,
) -> Situation:
    """Only from what this agent knows: its place, its sheet, its feelings and where it
    last saw the others."""
    me = profile.agent_id
    here = state.positions.get(me, "")
    feared = [fear for fear in profile.core.fears if fear.lower() in event.description.lower()]
    threat = (
        event.origin != me
        and event.kind in DANGER | NEWS
        and (bool(feared) or profile.relation_to(event.origin).fears >= THREAT_FEAR)
    )
    names = {"sempre"}
    protected = ""
    if threat:
        names.add("ameaca")
        protected = next(
            (
                other
                for other in sorted(profile.relations)
                if profile.relation_to(other).protects >= PROTECTS
                and _near(spatial, other, event.place)
            ),
            "",
        )
        if protected:
            names.add("protegido_em_perigo")
    news = event.kind in NEWS and event.origin != me and not threat
    if news and profile.emotion.curiosity >= CURIOUS:
        names.add("novidade")
    company = next(
        (
            other
            for other, place in sorted(state.positions.items())
            if place == here and other != me and profile.relation_to(other).fears < THREAT_FEAR
        ),
        "",
    )
    if company and not threat:
        names.add("companhia")
    if overdue(profile, state, now) or not profile.core.bounds.active_at(now.minute):
        if profile.core.bounds.home and here != profile.core.bounds.home:
            names.add("fora_do_limite")
    if profile.emotion.hunger >= HUNGRY and not has_food(here):
        names.add("fome")
    home = profile.core.bounds.home
    if profile.emotion.tiredness >= TIRED and home and here != home:
        names.add("cansaco")
    if not profile.core.bounds.active_at(now.minute):
        # Resting outside its hours: nothing moves it but going home, and only danger in
        # its sight to someone it protects makes it speak (a short warning from where it is).
        if protected and within_sight(here, event.place):
            names.add("alerta_em_repouso")
        names &= {"sempre", "fora_do_limite", "alerta_em_repouso"}
    if names <= {"sempre", "companhia"}:
        names.add("sem_novidade")
    return Situation(frozenset(names), protected, company)


def ranked(vocabulary: tuple[Reaction, ...], situation: Situation) -> list[Reaction]:
    """The reactions that fit, best first; the planner takes the first it can carry out."""
    fitting = [r for r in vocabulary if situation.names & set(r.when)]
    return sorted(fitting, key=lambda r: (r.priority, r.name))


def _near(spatial: SpatialMemory, other: str, place: str) -> bool:
    seen = spatial.last_seen(other)
    return seen is not None and within_sight(seen.place, place)
