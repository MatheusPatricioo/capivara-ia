"""Reaction to an event and the plan in layers: the vocabulary comes from data and
permissions, the situation from what the agent itself knows, and the plan keeps the intent
of the period, the steps and the action now, all in the audit log."""

import json
from pathlib import Path

import pytest

from src.application.society.garden_scene import at, build_loop
from src.application.society.social_loop import SocialLoop
from src.domain.society.audit import Stage
from src.domain.society.episode import MemoryKind
from src.domain.society.garden_map import FENCE, GARDEN, IN_THE_LAKE, LAKE_SHORE, PASSAGE
from src.domain.society.profile import Action, AgentCore, AgentProfile, Bounds, Relation
from src.domain.society.reaction import INITIAL_VOCABULARY, ranked, read_situation
from src.domain.society.sheet import InvalidSheetError
from src.domain.society.sim_time import SimTime
from src.domain.society.spatial import SpatialMemory
from src.domain.society.world_event import EventKind, WorldEvent
from src.domain.society.world_rules import WorldState
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_sheets import read_sheet, read_sheets

NOON = SimTime(1, 12 * 60)
PREDATOR_AT_THE_FENCE = WorldEvent(
    "e1", EventKind.PREDATOR_APPEARED, "predador", FENCE, NOON, "o predador apareceu na cerca"
)


def cast() -> dict[str, AgentProfile]:
    return {sheet.agent_id: sheet.profile() for sheet in read_sheets()}


def animal(relations: dict[str, Relation], bounds: Bounds | None = None) -> AgentProfile:
    core = AgentCore(
        "bicho",
        "Bicho",
        "teste",
        "teste",
        (),
        (),
        frozenset(Action),
        0.5,
        fears=("predador",),
        bounds=bounds or Bounds(),
        reactions=INITIAL_VOCABULARY,
    )
    return AgentProfile(core, goals=(), relations=relations)


def first_reaction(profile: AgentProfile, state: WorldState, spatial: SpatialMemory) -> str:
    situation = read_situation(profile, PREDATOR_AT_THE_FENCE, state, spatial, NOON)
    return ranked(profile.core.reactions, situation)[0].name


@pytest.fixture
def loop() -> tuple[SocialLoop, InMemoryAuditTrail]:
    trail = InMemoryAuditTrail()
    return build_loop(7, trail, read_sheets()), trail


def test_a_sheet_picks_its_reactions_from_the_initial_vocabulary() -> None:
    names = list(dict.fromkeys(r.name for r in cast()["peninha"].core.reactions))

    assert names == ["avisar", "mudar de rota", "proteger", "fugir", "manter", "observar"]


def test_a_sheet_adds_reactions_of_its_own() -> None:
    assert "pedir ajuda" in [r.name for r in cast()["carlinhos"].core.reactions]


def test_without_permission_to_speak_there_is_no_conversation_to_choose() -> None:
    predator = cast()["predador"]

    assert "conversar" not in [r.name for r in predator.core.reactions]


def write(folder: Path, extra: dict[str, object]) -> Path:
    sheet = {
        "agent_id": "visitante",
        "name": "Visitante",
        "species": "teste",
        "role": "sem regras",
        "credulity": 0.5,
        "permissions": ["move", "observe"],
        "start_place": GARDEN,
        **extra,
    }
    path = folder / "visitante.json"
    path.write_text(json.dumps(sheet), encoding="utf-8")
    return path


def test_a_reaction_of_its_own_needs_the_permission_for_its_action(tmp_path: Path) -> None:
    shout = {
        "name": "gritar",
        "action": "speak",
        "target": "aqui",
        "when": ["ameaca"],
        "priority": 1,
    }

    with pytest.raises(InvalidSheetError, match="sem permissao"):
        read_sheet(write(tmp_path, {"own_reactions": [shout]}))


def test_a_reaction_that_does_not_exist_is_refused(tmp_path: Path) -> None:
    with pytest.raises(InvalidSheetError, match="reacao inexistente"):
        read_sheet(write(tmp_path, {"reactions": ["voar"]}))


def test_a_reaction_of_its_own_with_an_unknown_situation_is_refused(tmp_path: Path) -> None:
    dig = {"name": "cavar", "action": "move", "target": "casa", "when": ["chuva"], "priority": 1}

    with pytest.raises(InvalidSheetError, match="situacao invalida"):
        read_sheet(write(tmp_path, {"own_reactions": [dig]}))


def test_a_threat_makes_it_flee() -> None:
    scared = animal({"predador": Relation(fears=0.8)})
    state = WorldState({"bicho": GARDEN, "predador": FENCE})

    assert first_reaction(scared, state, SpatialMemory("bicho")) == "fugir"


def test_with_someone_it_protects_near_the_danger_it_protects_first() -> None:
    guardian = animal({"filhote": Relation(protects=0.9)})
    spatial = SpatialMemory("bicho")
    spatial.see("filhote", FENCE, NOON)

    assert first_reaction(guardian, WorldState({"bicho": GARDEN}), spatial) == "proteger"


def test_away_too_long_it_changes_route_home_before_anything_else() -> None:
    wanderer = animal({}, Bounds(home=IN_THE_LAKE, max_minutes_away=60))
    state = WorldState({"bicho": GARDEN}, last_home={"bicho": SimTime(1, 9 * 60)})

    assert first_reaction(wanderer, state, SpatialMemory("bicho")) == "mudar de rota"


def test_the_duck_flees_a_predator_near_the_lake(
    loop: tuple[SocialLoop, InMemoryAuditTrail],
) -> None:
    society, trail = loop

    society.handle(
        WorldEvent(
            "e1", EventKind.PREDATOR_APPROACHED, "predador", IN_THE_LAKE, NOON, "o predador no lago"
        )
    )

    plans = [e.text for e in trail.entries if e.agent == "antonio" and e.stage is Stage.PLAN]
    assert plans == ["fugir: ir para jardim"]


def test_the_axolotl_asks_for_help_when_someone_is_with_it(
    loop: tuple[SocialLoop, InMemoryAuditTrail],
) -> None:
    society, trail = loop
    society.handle(
        WorldEvent("e1", EventKind.ENTERED_AREA, "filhote", IN_THE_LAKE, at(1, 11), "nadou")
    )

    society.handle(
        WorldEvent(
            "e2",
            EventKind.PREDATOR_APPROACHED,
            "predador",
            LAKE_SHORE,
            NOON,
            "o predador na margem",
        )
    )

    said = [e.text for e in trail.entries if e.agent == "carlinhos" and e.stage is Stage.SPEECH]
    assert said == ['"Filhotinha, eu vi: o predador na margem."']


def test_every_plan_has_the_intent_of_its_period(
    loop: tuple[SocialLoop, InMemoryAuditTrail],
) -> None:
    society, trail = loop

    society.handle(PREDATOR_AT_THE_FENCE)

    periods = {e.agent: e.data["period"] for e in trail.entries if e.stage is Stage.PLAN}
    assert (periods["peninha"], periods["mae"]) == (
        "tarde: ficar recolhida",
        "tarde: manter a filha segura",
    )


def test_a_new_plan_joins_the_memory_stream(
    loop: tuple[SocialLoop, InMemoryAuditTrail],
) -> None:
    society, _ = loop

    society.handle(PREDATOR_AT_THE_FENCE)

    plans = [e for e in society.society.memories["mae"].all() if e.kind is MemoryKind.PLAN]
    assert plans[0].summary.startswith("plano: ")


def test_nobody_new_is_born_knowing_about_the_fence_or_the_predator(
    loop: tuple[SocialLoop, InMemoryAuditTrail],
) -> None:
    society, _ = loop
    newcomers = ("antonio", "carlinhos", "jurema", "peninha")

    known = [society.society.memories[a].all() for a in newcomers]
    beliefs = [society.society.profiles[a].beliefs for a in newcomers]

    assert (known, beliefs) == ([[], [], [], []], [[], [], [], []])


def test_each_one_knows_only_the_places_it_has_seen(
    loop: tuple[SocialLoop, InMemoryAuditTrail],
) -> None:
    society, _ = loop

    places = {a: society.society.spatial[a].places for a in ("carlinhos", "peninha")}

    assert PASSAGE not in places["peninha"]
    assert places["carlinhos"] == {IN_THE_LAKE}
