"""The local model behind the planner and the reflector: it only picks among what the rules
can carry out and words a hypothesis; anything else, or a failure, and the rules answer.
A world lived with it replays the same from the journal, without asking it again."""

from src.application.society.garden_scene import at, build_loop, first_day
from src.application.society.journal import (
    Checkpoint,
    Happened,
    JournalingModel,
    ModelAnswer,
    replay,
)
from src.application.society.model_mind import ModelChooser, ModelReflector
from src.application.society.ports import Moment
from src.application.society.rule_based_mind import RuleBasedPlanner, RuleBasedReflector
from src.application.society.world_session import SocietyWorldSession
from src.domain.language_model import (
    ChatMessage,
    LanguageModelError,
    StructuredReply,
)
from src.domain.society.audit import Stage
from src.domain.society.episode import Recalled
from src.domain.society.garden_map import GARDEN
from src.domain.society.profile import AgentProfile
from src.domain.society.world_event import EventKind, WorldEvent
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_journal_store import InMemorySocietyJournal, from_row, to_row
from src.infrastructure.society_sheets import read_sheets
from src.run_society_replay import same_state

SEED = 7
WORLD = "jardim"


class LastOption:
    """Picks the last option offered, and words every thought the same way."""

    def __init__(self, thought: str = "a cerca muda tudo") -> None:
        self.thought = thought
        self.picked: list[str] = []

    def complete_json(
        self, messages: list[ChatMessage], schema: dict[str, object]
    ) -> StructuredReply:
        properties = schema["properties"]
        assert isinstance(properties, dict)
        if "reacao" in properties:
            choice = properties["reacao"]["enum"][-1]
            self.picked.append(choice)
            return StructuredReply({"reacao": choice})
        return StructuredReply({"hipotese": self.thought})


class Answers:
    def __init__(self, data: dict[str, object]) -> None:
        self.data = data

    def complete_json(
        self, messages: list[ChatMessage], schema: dict[str, object]
    ) -> StructuredReply:
        return StructuredReply(self.data)


class Offline:
    def complete_json(
        self, messages: list[ChatMessage], schema: dict[str, object]
    ) -> StructuredReply:
        raise LanguageModelError("ollama offline")


def a_moment_with_options() -> tuple[ModelChooser, list[str]]:
    return ModelChooser(Answers({"reacao": "fugir: ir para abrigo"})), [
        "observar: observar",
        "fugir: ir para abrigo",
    ]


def recalled() -> list[Recalled]:
    loop = build_loop(SEED, InMemoryAuditTrail(), read_sheets())
    loop.handle(
        WorldEvent("p1", EventKind.PREDATOR_APPEARED, "predador", GARDEN, at(1, 9), "o predador")
    )
    return loop.society.memories["mae"].recall("o predador", at(1, 9), 5)


def mother() -> AgentProfile:
    return build_loop(SEED, InMemoryAuditTrail(), read_sheets()).society.profiles["mae"]


def first_moment() -> Moment:
    """A real moment of the duck's, to give the chooser something to describe."""
    loop = build_loop(SEED, InMemoryAuditTrail(), read_sheets())
    society = loop.society
    event = WorldEvent(
        "p1", EventKind.PREDATOR_APPEARED, "predador", GARDEN, at(1, 9), "o predador"
    )
    return Moment(
        society.profiles["antonio"],
        recalled(),
        society.memories["antonio"],
        society.state,
        at(1, 9),
        society.spatial["antonio"],
        event,
        {a: p.core.name for a, p in society.profiles.items()},
    )


def test_the_model_picks_one_of_the_options() -> None:
    chooser, options = a_moment_with_options()

    assert chooser.choose(first_moment(), options) == 1


def test_an_answer_out_of_the_options_or_a_failure_keeps_the_first() -> None:
    _, options = a_moment_with_options()
    moment = first_moment()

    picked = [
        ModelChooser(Answers({"reacao": "atravessar a cerca"})).choose(moment, options),
        ModelChooser(Offline()).choose(moment, options),
    ]

    assert picked == [0, 0]


def test_a_reflection_is_worded_as_a_hypothesis() -> None:
    reflector = ModelReflector(
        Answers({"hipotese": "O predador volta a noite."}), RuleBasedReflector()
    )

    assert reflector.hypothesis(mother(), recalled()) == "Talvez o predador volta a noite."


def test_list_marks_before_the_thought_are_dropped() -> None:
    reflector = ModelReflector(Answers({"hipotese": "- #Talvez chova."}), RuleBasedReflector())

    assert reflector.hypothesis(mother(), recalled()) == "Talvez chova."


def test_without_a_usable_thought_the_rules_reflect() -> None:
    rules = RuleBasedReflector()
    profile, memories = mother(), recalled()

    thoughts = [
        ModelReflector(model, rules).hypothesis(profile, memories)
        for model in (Offline(), Answers({"hipotese": ""}), Answers({"hipotese": "x" * 200}))
    ]

    assert thoughts == [rules.hypothesis(profile, memories)] * 3


def test_in_the_world_the_model_chooses_and_the_rules_still_judge() -> None:
    model = LastOption()
    trail = InMemoryAuditTrail()
    loop = build_loop(SEED, trail, read_sheets(), model=model)

    for event in first_day():
        loop.handle(event)

    plans = " ".join(e.text for e in trail.entries if e.stage is Stage.PLAN)
    tried = sum(e.stage is Stage.ACTION for e in trail.entries)
    judged = sum(e.stage is Stage.VERDICT for e in trail.entries)
    assert model.picked
    assert all(choice in plans for choice in model.picked)
    assert tried == judged


def test_its_thoughts_are_hypotheses_never_facts() -> None:
    loop = build_loop(SEED, InMemoryAuditTrail(), read_sheets(), model=LastOption())

    for event in first_day():
        loop.handle(event)

    from_model = [
        b
        for p in loop.society.profiles.values()
        for b in p.beliefs
        if b.statement == "Talvez a cerca muda tudo"
    ]
    assert from_model
    assert all(b.is_hypothesis and b.confidence < 0.5 for b in from_model)


def test_a_world_lived_with_the_model_replays_without_asking_it() -> None:
    journal = InMemorySocietyJournal()
    trail = InMemoryAuditTrail()
    model = JournalingModel(LastOption(), lambda entry: journal.append(WORLD, entry))
    world = build_loop(SEED, trail, read_sheets(), model=model)
    journal.append(WORLD, Checkpoint(world.snapshot(), with_past=False, with_model=True))
    session = SocietyWorldSession(world, on_event=[lambda e: journal.append(WORLD, Happened(e))])
    for event in first_day():
        session.receive(event)
    replayed = InMemoryAuditTrail()

    loop = replay(journal.entries(WORLD), RuleBasedPlanner(), replayed, None, RuleBasedReflector())

    assert [e.narrated() for e in replayed.entries] == [e.narrated() for e in trail.entries]
    assert same_state(loop.snapshot(), world.snapshot())


def test_a_failed_answer_is_journaled_and_kept() -> None:
    journal = InMemorySocietyJournal()
    model = JournalingModel(Offline(), lambda entry: journal.append(WORLD, entry))
    event = WorldEvent(
        "p1", EventKind.PREDATOR_APPEARED, "predador", GARDEN, at(1, 9), "o predador"
    )
    loop = build_loop(SEED, InMemoryAuditTrail(), read_sheets(), model=model)

    loop.handle(event)

    stored = [from_row(*to_row(e)) for e in journal.entries(WORLD)]
    assert stored == journal.entries(WORLD)
    assert {e.data is None for e in stored if isinstance(e, ModelAnswer)} == {True}
