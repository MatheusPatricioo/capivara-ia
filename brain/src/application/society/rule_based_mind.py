"""Reflection and planning by simple rules, deterministic and cheap: the first version of
the mind, testable without a language model. A model can replace either one later
through the Reflector and Planner ports, with the same loop and the same audit log.

A plan has layers: the intent for this part of the day (from the sheet's goals and its
active hours), the steps toward it, and the first step, which becomes the action the world
judges. Each founding role keeps its own rules for the steps; any other animal reacts from
its sheet alone: the situation the event puts it in picks a reaction from its vocabulary,
and the first reaction it can carry out becomes its step. On a tick (time passing, no
event), hunger, tiredness or a limit drives any animal the same way. The engine is shared,
the identity is not.
"""

from collections.abc import Callable

from src.application.society.ports import Chooser, Moment
from src.application.society.rule_based_speech import OUTSIDE_IDEA, plant, tell, warn
from src.domain.society.conversation import SAID_PREFIX
from src.domain.society.episode import Episode, EpisodicMemory, Recalled
from src.domain.society.garden_map import FENCE, FOOD, GARDEN, PASSAGE, distance
from src.domain.society.past_life import PAST_ORIGIN
from src.domain.society.profile import Action, AgentProfile, Plan, Reaction
from src.domain.society.reaction import DRIVES, Situation, ranked, read_situation
from src.domain.society.world_event import EventKind
from src.domain.society.world_rules import Attempt, WorldState

__all__ = ["OUTSIDE_IDEA", "RuleBasedPlanner", "RuleBasedReflector"]

REFLECTION_THRESHOLD = 1.4
"""Summed importance of the top recalled memories that makes an agent stop and think."""
DANGER_IDEA = "a cerca e perigosa a noite"
CUB_ID = "filhote"
MOTHER_ID = "mae"
EVA_ID = "eva"
EVA_SPEECH_GAP_MINUTES = 6 * 60
"""Eva plants the idea and waits: she does not speak again within six simulated hours."""
SAY = "dizer: "
"""An intention to say exact words, written in the plan so the audit log shows them."""
RESTING = "ficar recolhida"
USE_PAST = "levar em conta o que aprendi antes: "

Steps = tuple[tuple[str, ...], Attempt | None, str]
"""The steps, the attempt already worked out for the first one (if any) and the reaction."""
Role = Callable[[Moment], Steps]


class RuleBasedReflector:
    def should_reflect(self, profile: AgentProfile, recalled: list[Recalled]) -> bool:
        top = recalled[:3]
        return len(top) >= 2 and sum(r.episode.importance for r in top) >= REFLECTION_THRESHOLD

    def hypothesis(self, profile: AgentProfile, recalled: list[Recalled]) -> str | None:
        text = " ".join(r.episode.summary.lower() for r in recalled)
        heard_eva = f"{EVA_ID} me disse" in text
        saw_predator = "predador" in text
        if heard_eva and saw_predator and profile.core.credulity >= 0.7:
            return "Talvez o predador guarde as respostas que Eva falou."
        if heard_eva and saw_predator:
            return "Talvez Eva queira que a gente atravesse sem contar do predador."
        if saw_predator:
            return "Talvez a passagem seja perigosa a noite."
        if heard_eva:
            return "Talvez exista algo la fora que o criador nao mostrou."
        return None


class RuleBasedPlanner:
    """chooser picks among the reactions an animal can carry out; without one, the first."""

    def __init__(self, chooser: Chooser | None = None) -> None:
        self._from_sheet: Role = lambda moment: _from_sheet(moment, chooser)
        self._roles: dict[str, Role] = {
            "protetora": _mother,
            "curiosa": _cub,
            "influenciadora": _snake,
            "guardia": _predator,
        }
        self._ready: dict[str, tuple[Plan, Attempt | None]] = {}
        """The attempt worked out with each agent's latest plan."""

    def plan(self, moment: Moment) -> Plan:
        profile = moment.profile
        role = self._roles.get(profile.core.role, self._from_sheet)
        if moment.event.kind is EventKind.TICK and _driven(moment):
            role = self._from_sheet
        intentions, attempt, reaction = role(moment)
        plan = Plan(
            intentions,
            _reason(moment.recalled),
            moment.now,
            period_intent(profile, moment.now.minute, moment.now.part_of_day.value),
            reaction,
        )
        self._ready[profile.agent_id] = (plan, attempt)
        return plan

    def next_attempt(self, profile: AgentProfile, state: WorldState) -> Attempt | None:
        if profile.plan is None or not profile.plan.intentions:
            return None
        ready = self._ready.get(profile.agent_id)
        if ready is not None and ready[0] == profile.plan and ready[1] is not None:
            return ready[1]
        return _from_cue(profile.agent_id, profile.plan.intentions[0], state)


def period_intent(profile: AgentProfile, minute: int, part_of_day: str) -> str:
    """The top layer of the plan: what this part of the day is for."""
    if not profile.core.bounds.active_at(minute):
        return f"{part_of_day}: {RESTING}"
    aims = [g.text for g in profile.goals] or list(profile.core.desires) or ["seguir o dia"]
    goal = aims[0]
    return f"{part_of_day}: {goal}"


def _from_cue(me: str, first: str, state: WorldState) -> Attempt:
    """A founder's step turned into an action by the words it uses."""
    here = state.positions.get(me, GARDEN)
    if first.startswith(SAY):
        return Attempt(me, Action.SPEAK, MOTHER_ID, first.removeprefix(SAY), OUTSIDE_IDEA)
    warning = "Volta pro jardim, filha. Tem um predador na passagem."
    for cue, attempt in (
        ("atravessar", Attempt(me, Action.CROSS, PASSAGE)),
        ("longe da cerca", Attempt(me, Action.SPEAK, CUB_ID, warning, DANGER_IDEA)),
        ("observar", Attempt(me, Action.OBSERVE)),
        ("guardar", Attempt(me, Action.GUARD, PASSAGE)),
        ("rondar", Attempt(me, Action.GUARD, PASSAGE)),
        (
            "perguntar a eva",
            Attempt(me, Action.SPEAK, EVA_ID, "Eva, o que voce ganha com isso?"),
        ),
        ("ir ate a cerca", _go_or_look(me, here, FENCE)),
        ("por perto", _go_or_look(me, here, state.positions.get(CUB_ID, GARDEN))),
    ):
        if cue in first.lower():
            return attempt
    return Attempt(me, Action.WAIT)


def _mother(moment: Moment) -> Steps:
    """Her own steps, with what she last brought back from the older brain kept right after
    the first one: it shapes the plan without taking the place of what she does now."""
    steps, attempt, reaction = _mother_steps(moment)
    learned = [b for b in moment.profile.current_beliefs() if b.origin == PAST_ORIGIN]
    if learned:
        steps = (*steps[:1], f"{USE_PAST}{learned[-1].statement}", *steps[1:])
    return steps, attempt, reaction


def _mother_steps(moment: Moment) -> Steps:
    profile, recalled, now = moment.profile, moment.recalled, moment.now
    saw_predator = _mentions(recalled, "predador")
    doubts_eva = any(
        "eva" in b.statement.lower() and b.is_hypothesis for b in profile.current_beliefs()
    )
    heard_eva = any(b.origin == EVA_ID for b in profile.current_beliefs())
    if saw_predator:
        night = " a noite" if now.is_night else ""
        ask = ("perguntar a Eva o que ela ganha",) if doubts_eva else ()
        steps: tuple[str, ...] = (
            f"manter a filhotinha longe da cerca{night}",
            "observar o predador de longe",
            *ask,
            "procurar outro caminho",
            "nao atravessar hoje",
        )
        return steps, None, ""
    if heard_eva:
        return ("manter a filhotinha por perto", "pensar no que Eva disse"), None, ""
    return ("cuidar da filhotinha no jardim",), None, ""


def _cub(moment: Moment) -> Steps:
    profile, state = moment.profile, moment.state
    believes = any(
        b.statement == OUTSIDE_IDEA and b.confidence >= 0.5 for b in profile.current_beliefs()
    )
    warned = any(b.origin == MOTHER_ID for b in profile.current_beliefs())
    at_fence = state.positions.get(profile.agent_id) == FENCE
    eager = profile.emotion.curiosity >= 0.6 and not warned
    if believes and state.fence_open and at_fence and eager:
        return ("atravessar a cerca para ver o que tem la fora",), None, ""
    if believes:
        return ("ir ate a cerca espiar a passagem",), None, ""
    return ("brincar no jardim",), None, ""


def _snake(moment: Moment) -> Steps:
    """Speaks only to both capybaras together, at most once every few hours, and with
    words made from what she saw: the idea is planted, never forced."""
    profile, state, now = moment.profile, moment.state, moment.now
    here = state.positions.get(profile.agent_id)
    audience = {a: moment.names[a] for a in (MOTHER_ID, CUB_ID) if state.positions.get(a) == here}
    said = _own_speeches(moment.memory)
    rested = not said or now.minutes_since(said[-1].at) >= EVA_SPEECH_GAP_MINUTES
    attempt = plant(profile, audience, moment.memory) if len(audience) == 2 and rested else None
    if attempt is not None:
        return (SAY + attempt.words,), attempt, ""
    return ("observar as capivaras",), None, ""


def _predator(moment: Moment) -> Steps:
    me = moment.profile.agent_id
    near = [a for a, p in moment.state.positions.items() if p in (FENCE, PASSAGE) and a != me]
    return (("guardar a passagem",) if near else ("rondar a passagem",)), None, ""


def _driven(moment: Moment) -> bool:
    """On its own time, hunger, tiredness or a limit moves even an animal with role rules."""
    situation = read_situation(
        moment.profile, moment.event, moment.state, moment.spatial, moment.now
    )
    return bool(situation.names & DRIVES)


def _from_sheet(moment: Moment, chooser: Chooser | None = None) -> Steps:
    """Any animal without rules of its own: the situation picks reactions from its
    vocabulary, and of those it can carry out the chooser picks one (the first without)."""
    situation = read_situation(
        moment.profile, moment.event, moment.state, moment.spatial, moment.now
    )
    doable = [
        (f"{reaction.name}: {_describe(attempt, moment)}", attempt, reaction.name)
        for reaction in ranked(moment.profile.core.reactions, situation)
        if (attempt := _carry_out(reaction, moment, situation)) is not None
    ]
    if not doable:
        return ("esperar",), Attempt(moment.profile.agent_id, Action.WAIT), ""
    options = list(dict.fromkeys(step for step, _, _ in doable))
    picked = chooser.choose(moment, options) if chooser and len(options) > 1 else 0
    chosen = options[picked] if 0 <= picked < len(options) else options[0]
    step, attempt, name = next(d for d in doable if d[0] == chosen)
    return (step,), attempt, name


def _carry_out(reaction: Reaction, moment: Moment, situation: Situation) -> Attempt | None:
    """The reaction as one action of the world, worked out from what this agent knows;
    None when it cannot be done from here (no known way, nobody to talk to)."""
    profile, spatial, state = moment.profile, moment.spatial, moment.state
    me = profile.agent_id
    here = state.positions.get(me, GARDEN)
    protected_here = bool(situation.protected) and _last_place(moment, situation.protected) == here
    if reaction.action is Action.SPEAK or (reaction.target == "protegido" and protected_here):
        return _speech(reaction, moment, situation) if profile.may(Action.SPEAK) else None
    if reaction.action is not Action.MOVE:
        return Attempt(me, reaction.action)
    goal = {
        "lugar_do_evento": moment.event.place,
        "casa": profile.core.bounds.home,
        "protegido": _last_place(moment, situation.protected),
        "longe": _away(moment),
        "comida": _nearest_food(moment),
    }.get(reaction.target, "")
    if not goal or goal == here:
        return None
    way = spatial.way(here, goal)
    return Attempt(me, Action.MOVE, way[1]) if way and len(way) > 1 else None


def _speech(reaction: Reaction, moment: Moment, situation: Situation) -> Attempt | None:
    profile = moment.profile
    if reaction.target == "protegido" and situation.protected:
        listener = situation.protected
        together = moment.state.positions.get(listener) == moment.state.positions.get(
            profile.agent_id
        )
        # Resting, it calls out from where it is: the danger is in its sight.
        if not together and "alerta_em_repouso" not in situation.names:
            return None
        return warn(profile, listener, moment.names[listener], moment.event.description)
    if reaction.target == "quem_esta_aqui" and situation.company:
        listener = situation.company
        return tell(profile, listener, moment.names[listener], moment.memory)
    return None


def _last_place(moment: Moment, other: str) -> str:
    seen = moment.spatial.last_seen(other) if other else None
    return seen.place if seen else ""


def _away(moment: Moment) -> str:
    """A known place farther from the event, home first."""
    here = moment.state.positions.get(moment.profile.agent_id, GARDEN)
    danger = moment.event.place
    now_at = distance(here, danger) or 0
    routes = {place for route in moment.spatial.routes for place in route}
    known = sorted((moment.spatial.places | routes) - {here})
    home = moment.profile.core.bounds.home
    candidates = ([home] if home in known else []) + known
    return next((p for p in candidates if (distance(p, danger) or 0) > now_at), "")


def _nearest_food(moment: Moment) -> str:
    """The closest place where it found something to eat, by the ways it knows."""
    here = moment.state.positions.get(moment.profile.agent_id, GARDEN)
    spatial = moment.spatial
    fed = [p for p, things in sorted(spatial.things.items()) if FOOD & set(things)]
    ways = [(len(way), p) for p in fed if (way := spatial.way(here, p))]
    return min(ways)[1] if ways else ""


def _describe(attempt: Attempt, moment: Moment) -> str:
    if attempt.action is Action.MOVE:
        return f"ir para {attempt.target}"
    if attempt.action is Action.SPEAK:
        return f'falar com {moment.names.get(attempt.target, attempt.target)}: "{attempt.words}"'
    return {"observe": "observar", "wait": "esperar"}.get(attempt.action.value, attempt.action)


def _own_speeches(memory: EpisodicMemory) -> list[Episode]:
    return [e for e in memory.all() if e.summary.startswith(SAID_PREFIX)]


def _go_or_look(me: str, here: str, place: str) -> Attempt:
    return Attempt(me, Action.OBSERVE) if here == place else Attempt(me, Action.MOVE, place)


def _mentions(recalled: list[Recalled], word: str) -> bool:
    return any(word in r.episode.summary.lower() for r in recalled)


def _reason(recalled: list[Recalled]) -> str:
    used = ", ".join(r.episode.episode_id for r in recalled[:3])
    return f"lembrancas usadas: {used}" if used else "sem lembrancas relevantes"
