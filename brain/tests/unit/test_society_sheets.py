"""Agent sheets: the founders come from data, a broken sheet stops the start with a clear
error, and a new animal joins the society with a sheet and no new code."""

import json
import shutil
from pathlib import Path

import pytest
from pydantic import ValidationError

from src.application.society.garden_scene import at, build_loop
from src.domain.society.audit import Stage
from src.domain.society.episode import MemorySource
from src.domain.society.garden_map import FENCE, GARDEN, LAKE_SHORE, PASSAGE
from src.domain.society.sheet import InvalidSheetError
from src.domain.society.world_event import EventKind, WorldEvent
from src.infrastructure.society_audit_trail import InMemoryAuditTrail
from src.infrastructure.society_sheets import FOUNDING_SHEETS_DIR, read_sheet, read_sheets

VISITOR: dict[str, object] = {
    "agent_id": "visitante",
    "name": "Visitante",
    "species": "teste",
    "role": "sem regras proprias",
    "credulity": 0.5,
    "permissions": ["move", "observe", "wait"],
    "start_place": FENCE,
    "fears": ["predador"],
    "starting_memories": [
        {"summary": "um predador me perseguiu perto da cerca", "place": FENCE, "importance": 0.9}
    ],
}


def write_sheet(folder: Path, sheet: dict[str, object]) -> Path:
    path = folder / f"{sheet['agent_id']}.json"
    path.write_text(json.dumps(sheet), encoding="utf-8")
    return path


@pytest.fixture
def cast_with_visitor(tmp_path: Path) -> Path:
    for founder in FOUNDING_SHEETS_DIR.glob("*.json"):
        shutil.copy(founder, tmp_path)
    write_sheet(tmp_path, VISITOR)
    return tmp_path


def test_the_whole_cast_comes_from_their_sheets() -> None:
    assert [sheet.agent_id for sheet in read_sheets()] == [
        "antonio",
        "carlinhos",
        "emily",
        "eva",
        "filhote",
        "jurema",
        "mae",
        "peninha",
        "predador",
    ]


def test_the_mothers_old_history_starts_as_her_memory() -> None:
    mother = next(sheet for sheet in read_sheets() if sheet.agent_id == "mae")

    sources = {episode.source for episode in mother.episodes()}

    assert sources == {MemorySource.HISTORY}


def test_a_sheet_knows_where_it_starts_and_what_it_was_given(tmp_path: Path) -> None:
    sheet = read_sheet(write_sheet(tmp_path, {**VISITOR, "known_places": [LAKE_SHORE]}))

    assert sheet.spatial_memory().places == {FENCE, LAKE_SHORE}


def test_a_sheet_with_a_place_outside_the_garden_is_refused(tmp_path: Path) -> None:
    path = write_sheet(tmp_path, {**VISITOR, "start_place": "lua"})

    with pytest.raises(InvalidSheetError, match="lua"):
        read_sheet(path)


def test_a_sheet_with_an_unknown_key_is_refused(tmp_path: Path) -> None:
    path = write_sheet(tmp_path, {**VISITOR, "superpoder": "voar"})

    with pytest.raises(ValidationError, match="superpoder"):
        read_sheet(path)


def test_a_sheet_with_a_value_out_of_range_is_refused(tmp_path: Path) -> None:
    path = write_sheet(tmp_path, {**VISITOR, "credulity": 1.5})

    with pytest.raises(ValidationError, match="credulity"):
        read_sheet(path)


def test_a_sheet_with_a_permission_that_does_not_exist_is_refused(tmp_path: Path) -> None:
    path = write_sheet(tmp_path, {**VISITOR, "permissions": ["teleport"]})

    with pytest.raises(ValidationError, match="permissions"):
        read_sheet(path)


def test_a_new_animal_lives_from_its_sheet_and_keeps_away_from_what_it_fears(
    cast_with_visitor: Path,
) -> None:
    trail = InMemoryAuditTrail()
    loop = build_loop(7, trail, read_sheets(cast_with_visitor))

    loop.handle(
        WorldEvent(
            "e1",
            EventKind.PREDATOR_APPEARED,
            "predador",
            PASSAGE,
            at(1, 13),
            "o predador apareceu na passagem",
        )
    )

    plans = [e.text for e in trail.entries if e.agent == "visitante" and e.stage is Stage.PLAN]
    assert any("fugir: ir para jardim" in plan for plan in plans)


def test_a_new_animal_knows_only_where_it_has_been(cast_with_visitor: Path) -> None:
    loop = build_loop(7, InMemoryAuditTrail(), read_sheets(cast_with_visitor))

    spatial = {memory.owner: memory for memory in loop.snapshot().spatial}

    assert spatial["visitante"].places == {FENCE}
    assert GARDEN in spatial["filhote"].places
