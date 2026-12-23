"""The test scene: the snake plants an idea, the predator takes the passage, the fence
opens, night falls, the cub tries to cross and wanders and the mother decides; next
morning everyone wakes with yesterday's memories.

It runs the same loop the world will drive; here the events come from a fixed list, so
two runs with the same seed give the same audit log.
"""

import random
from collections.abc import Sequence

from src.application.society.founding_agents import found_society
from src.application.society.model_mind import ModelChooser, ModelReflector
from src.application.society.ports import AuditTrail, Body, PastLife, Reflector
from src.application.society.rule_based_mind import RuleBasedPlanner, RuleBasedReflector
from src.application.society.snapshot import SocietySnapshot
from src.application.society.social_loop import SocialLoop
from src.domain.language_model import StructuredLanguageModel
from src.domain.society.conversation import Utterance
from src.domain.society.garden_map import FENCE, GARDEN, PASSAGE
from src.domain.society.sheet import AgentSheet
from src.domain.society.sim_time import SimTime
from src.domain.society.world_event import EventKind, WorldEvent

MOTHER_WARNING = "Tem um predador na passagem, e a cerca esta aberta."
LEFT_OUT = "e a cerca esta aberta"


def build_loop(
    seed: int,
    trail: AuditTrail,
    sheets: Sequence[AgentSheet],
    reflection: bool = True,
    body: Body | None = None,
    past_life: PastLife | None = None,
    model: StructuredLanguageModel | None = None,
) -> SocialLoop:
    """A new garden society, as its sheets describe it."""
    rng = random.Random(seed)
    society = found_society(sheets)
    planner, reflector = minds(reflection, model)
    return SocialLoop(society, planner, trail, rng, reflector, body, past_life)


def resume_loop(
    snapshot: SocietySnapshot,
    trail: AuditTrail,
    reflection: bool = True,
    body: Body | None = None,
    newcomers: Sequence[AgentSheet] = (),
    past_life: PastLife | None = None,
    model: StructuredLanguageModel | None = None,
) -> SocialLoop:
    """The garden society where a saved run stopped, with the same minds as build_loop.
    Sheets of animals the saved world does not have yet bring them in."""
    planner, reflector = minds(reflection, model)
    loop = SocialLoop.resume(snapshot, planner, trail, reflector, body, past_life)
    for sheet in newcomers:
        if sheet.agent_id not in loop.society.profiles:
            loop.welcome(
                sheet.profile(), sheet.episodes(), sheet.spatial_memory(), sheet.start_place
            )
    return loop


def minds(
    reflection: bool, model: StructuredLanguageModel | None
) -> tuple[RuleBasedPlanner, Reflector | None]:
    """The rules alone, or with a local model choosing reactions and wording reflections."""
    rules: Reflector | None = RuleBasedReflector() if reflection else None
    if model is None:
        return RuleBasedPlanner(), rules
    reflector = None if rules is None else ModelReflector(model, rules)
    return RuleBasedPlanner(ModelChooser(model)), reflector


def at(day: int, hour: int, minute: int = 0) -> SimTime:
    return SimTime(day, hour * 60 + minute)


def run_garden_scene(
    seed: int, trail: AuditTrail, sheets: Sequence[AgentSheet], reflection: bool = True
) -> SocialLoop:
    loop = build_loop(seed, trail, sheets, reflection)
    for event in first_day():
        loop.handle(event)
    loop.retell("mae", Utterance("mae", MOTHER_WARNING), (LEFT_OUT,), at(1, 19, 30))
    loop.new_day(WorldEvent("e12", EventKind.DAY_STARTED, "world", GARDEN, at(2, 6), "amanheceu"))
    return loop


def first_day() -> list[WorldEvent]:
    return [
        WorldEvent("e1", EventKind.DAY_STARTED, "world", GARDEN, at(1, 6), "amanheceu no jardim"),
        WorldEvent(
            "e2", EventKind.ENTERED_AREA, "mae", FENCE, at(1, 9), "a mae chegou perto da cerca"
        ),
        WorldEvent(
            "e3",
            EventKind.ENTERED_AREA,
            "filhote",
            FENCE,
            at(1, 9, 5),
            "a filhotinha chegou perto da cerca",
        ),
        WorldEvent(
            "e4", EventKind.ENTERED_AREA, "mae", GARDEN, at(1, 12), "a mae voltou para o jardim"
        ),
        WorldEvent(
            "e5",
            EventKind.ENTERED_AREA,
            "filhote",
            GARDEN,
            at(1, 12, 5),
            "a filhotinha voltou para o jardim",
        ),
        WorldEvent(
            "e6",
            EventKind.PREDATOR_APPEARED,
            "predador",
            PASSAGE,
            at(1, 13, 50),
            "o predador apareceu na passagem",
        ),
        WorldEvent("e7", EventKind.FENCE_OPENED, "creator", FENCE, at(1, 14), "a cerca se abriu"),
        WorldEvent("e8", EventKind.NIGHT_FELL, "world", GARDEN, at(1, 18, 30), "anoiteceu"),
        WorldEvent(
            "e9",
            EventKind.CUB_WANDERED,
            "filhote",
            FENCE,
            at(1, 19, 10),
            "a filhotinha se afastou ate a cerca",
        ),
        WorldEvent(
            "e10",
            EventKind.PREDATOR_APPROACHED,
            "predador",
            PASSAGE,
            at(1, 19, 15),
            "o predador se aproximou da cerca pela passagem",
        ),
    ]
