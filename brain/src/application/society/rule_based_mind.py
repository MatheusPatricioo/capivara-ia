"""Reflection and planning by simple rules, deterministic and cheap: the first version of
the mind, testable without a language model. A model can replace either one later
through the Reflector and Planner ports, with the same loop and the same audit log.

Plans are intentions revised at every event, not fixed orders. Each role keeps its own
rules; the engine is shared, the identity is not.
"""

from collections.abc import Callable

from src.domain.society.conversation import SAID_PREFIX
from src.domain.society.episode import Episode, EpisodicMemory, Recalled
from src.domain.society.garden_map import FENCE, GARDEN, PASSAGE
from src.domain.society.profile import Action, AgentProfile, Plan
from src.domain.society.sim_time import SimTime
from src.domain.society.world_rules import Attempt, WorldState

REFLECTION_THRESHOLD = 1.4
"""Summed importance of the top recalled memories that makes an agent stop and think."""
OUTSIDE_IDEA = "as respostas estao la fora"
DANGER_IDEA = "a cerca e perigosa a noite"
CUB_ID = "filhote"
MOTHER_ID = "mae"
EVA_ID = "eva"
EVA_LINES = (
    "O que voces procuram nao esta no jardim. Esta la fora.",
    "As respostas estao la fora, depois da cerca.",
    "Voces nunca se perguntaram o que tem do outro lado?",
)
"""Eva says them in turn, so she never repeats the line she said last."""
EVA_SPEECH_GAP_MINUTES = 6 * 60
"""Eva plants the idea and waits: she does not speak again within six simulated hours."""
SAY = "dizer: "
"""An intention to say exact words, written in the plan so the audit log shows them."""

Role = Callable[
    [AgentProfile, list[Recalled], EpisodicMemory, WorldState, SimTime], tuple[str, ...]
]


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
    def __init__(self) -> None:
        self._roles: dict[str, Role] = {
            "protetora": _mother,
            "curiosa": _cub,
            "influenciadora": _snake,
            "guardia": _predator,
        }

    def plan(
        self,
        profile: AgentProfile,
        recalled: list[Recalled],
        memory: EpisodicMemory,
        state: WorldState,
        now: SimTime,
    ) -> Plan:
        intentions = self._roles[profile.core.role](profile, recalled, memory, state, now)
        return Plan(intentions, _reason(recalled), now)

    def next_attempt(self, profile: AgentProfile, state: WorldState) -> Attempt | None:
        if profile.plan is None or not profile.plan.intentions:
            return None
        first = profile.plan.intentions[0]
        me, here = profile.agent_id, state.positions.get(profile.agent_id, GARDEN)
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


def _mother(
    profile: AgentProfile,
    recalled: list[Recalled],
    memory: EpisodicMemory,
    state: WorldState,
    now: SimTime,
) -> tuple[str, ...]:
    saw_predator = _mentions(recalled, "predador")
    doubts_eva = any(
        "eva" in b.statement.lower() and b.is_hypothesis for b in profile.current_beliefs()
    )
    heard_eva = any(b.origin == EVA_ID for b in profile.current_beliefs())
    if saw_predator:
        night = " a noite" if now.is_night else ""
        ask = ("perguntar a Eva o que ela ganha",) if doubts_eva else ()
        return (
            f"manter a filhotinha longe da cerca{night}",
            "observar o predador de longe",
            *ask,
            "procurar outro caminho",
            "nao atravessar hoje",
        )
    if heard_eva:
        return ("manter a filhotinha por perto", "pensar no que Eva disse")
    return ("cuidar da filhotinha no jardim",)


def _cub(
    profile: AgentProfile,
    recalled: list[Recalled],
    memory: EpisodicMemory,
    state: WorldState,
    now: SimTime,
) -> tuple[str, ...]:
    believes = any(
        b.statement == OUTSIDE_IDEA and b.confidence >= 0.5 for b in profile.current_beliefs()
    )
    warned = any(b.origin == MOTHER_ID for b in profile.current_beliefs())
    at_fence = state.positions.get(profile.agent_id) == FENCE
    eager = profile.emotion.curiosity >= 0.6 and not warned
    if believes and state.fence_open and at_fence and eager:
        return ("atravessar a cerca para ver o que tem la fora",)
    if believes:
        return ("ir ate a cerca espiar a passagem",)
    return ("brincar no jardim",)


def _snake(
    profile: AgentProfile,
    recalled: list[Recalled],
    memory: EpisodicMemory,
    state: WorldState,
    now: SimTime,
) -> tuple[str, ...]:
    """Speaks only to both capybaras together, at most once every few hours, and each time
    with the next line: the idea is planted, never forced."""
    here = state.positions.get(profile.agent_id)
    audience = [a for a in (MOTHER_ID, CUB_ID) if state.positions.get(a) == here]
    said = _own_speeches(memory)
    rested = not said or now.minutes_since(said[-1].at) >= EVA_SPEECH_GAP_MINUTES
    if len(audience) == 2 and rested:
        return (SAY + EVA_LINES[len(said) % len(EVA_LINES)],)
    return ("observar as capivaras",)


def _predator(
    profile: AgentProfile,
    recalled: list[Recalled],
    memory: EpisodicMemory,
    state: WorldState,
    now: SimTime,
) -> tuple[str, ...]:
    near = [
        a for a, p in state.positions.items() if p in (FENCE, PASSAGE) and a != profile.agent_id
    ]
    return ("guardar a passagem",) if near else ("rondar a passagem",)


def _own_speeches(memory: EpisodicMemory) -> list[Episode]:
    return [e for e in memory.all() if e.summary.startswith(SAID_PREFIX)]


def _go_or_look(me: str, here: str, place: str) -> Attempt:
    return Attempt(me, Action.OBSERVE) if here == place else Attempt(me, Action.MOVE, place)


def _mentions(recalled: list[Recalled], word: str) -> bool:
    return any(word in r.episode.summary.lower() for r in recalled)


def _reason(recalled: list[Recalled]) -> str:
    used = ", ".join(r.episode.episode_id for r in recalled[:3])
    return f"lembrancas usadas: {used}" if used else "sem lembrancas relevantes"
