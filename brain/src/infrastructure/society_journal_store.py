"""Where a world's journal is kept: in memory (tests) or in the project's PostgreSQL
(brain/database/init/005_create_society_journal.sql). Entries are only added."""

import copy
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import TypeAdapter

from src.application.society.journal import (
    Checkpoint,
    Happened,
    JournalEntry,
    ModelAnswer,
    PastAnswer,
)
from src.application.society.snapshot import SocietySnapshot
from src.domain.society.episode import Episode
from src.domain.society.past_life import PastFinding
from src.domain.society.profile import AgentProfile
from src.domain.society.sim_time import SimTime
from src.domain.society.spatial import SpatialMemory
from src.domain.society.world_event import WorldEvent
from src.domain.society.world_rules import WorldState

CONNECT_TIMEOUT_SECONDS: Final = 3
INSERT_ENTRY: Final = "INSERT INTO society_journal (world_id, kind, body) VALUES (%s, %s, %s)"
SELECT_ENTRIES: Final = "SELECT kind, body FROM society_journal WHERE world_id = %s ORDER BY seq"

_PROFILES = TypeAdapter(list[AgentProfile])
_EPISODES = TypeAdapter(list[Episode])
_SPATIAL = TypeAdapter(list[SpatialMemory])
_STATE = TypeAdapter(WorldState)
_TIME = TypeAdapter(SimTime)
_EVENT = TypeAdapter(WorldEvent)
# JSON turns random.getstate()'s tuples into lists; this brings them back for setstate.
_RANDOM_STATE = TypeAdapter(tuple[int, tuple[int, ...], float | None])


class InMemorySocietyJournal:
    def __init__(self) -> None:
        self._journals: dict[str, list[JournalEntry]] = {}

    def append(self, world_id: str, entry: JournalEntry) -> None:
        self._journals.setdefault(world_id, []).append(copy.deepcopy(entry))

    def entries(self, world_id: str) -> list[JournalEntry]:
        return copy.deepcopy(self._journals.get(world_id, []))


class PostgresSocietyJournal:
    """One short connection per call. Raises psycopg.Error when the database is offline."""

    def __init__(self, conninfo: str) -> None:
        self._conninfo = conninfo

    def append(self, world_id: str, entry: JournalEntry) -> None:
        kind, body = to_row(entry)
        with self._connect() as connection:
            connection.execute(INSERT_ENTRY, (world_id, kind, Jsonb(body)))

    def entries(self, world_id: str) -> list[JournalEntry]:
        with self._connect() as connection:
            rows = connection.execute(SELECT_ENTRIES, (world_id,)).fetchall()
        return [from_row(row["kind"], row["body"]) for row in rows]

    def _connect(self) -> psycopg.Connection[dict[str, Any]]:
        return psycopg.connect(
            self._conninfo, connect_timeout=CONNECT_TIMEOUT_SECONDS, row_factory=dict_row
        )


def to_row(entry: JournalEntry) -> tuple[str, dict[str, Any]]:
    if isinstance(entry, Checkpoint):
        flags = {"with_past": entry.with_past, "with_model": entry.with_model}
        return "checkpoint", {**_snapshot_json(entry.snapshot), **flags}
    if isinstance(entry, Happened):
        return "event", _EVENT.dump_python(entry.event, mode="json")
    if isinstance(entry, ModelAnswer):
        return "model_answer", {"prompt": entry.prompt, "data": entry.data}
    found = [{"text": f.text, "sources": list(f.sources)} for f in entry.found]
    return "past_answer", {"cue": entry.cue, "found": found}


def from_row(kind: str, body: dict[str, Any]) -> JournalEntry:
    if kind == "checkpoint":
        return Checkpoint(
            _snapshot_from(body), bool(body["with_past"]), bool(body.get("with_model", False))
        )
    if kind == "event":
        return Happened(_EVENT.validate_python(body))
    if kind == "model_answer":
        return ModelAnswer(str(body["prompt"]), body["data"])
    # Answers journaled before the findings had sources kept only "lines".
    found = body.get("found") or [{"text": line} for line in body.get("lines", [])]
    return PastAnswer(
        str(body["cue"]),
        tuple(PastFinding(str(f["text"]), tuple(f.get("sources", ()))) for f in found),
    )


def _snapshot_json(snapshot: SocietySnapshot) -> dict[str, Any]:
    return {
        "profiles": _PROFILES.dump_python(snapshot.profiles, mode="json"),
        "episodes": _EPISODES.dump_python(snapshot.episodes, mode="json"),
        "state": _STATE.dump_python(snapshot.state, mode="json"),
        "clock": _TIME.dump_python(snapshot.clock, mode="json"),
        "next_step": snapshot.next_step,
        "next_id": snapshot.next_id,
        "random_state": snapshot.random_state,
        "spatial": _SPATIAL.dump_python(snapshot.spatial, mode="json"),
    }


def _snapshot_from(body: dict[str, Any]) -> SocietySnapshot:
    return SocietySnapshot(
        _PROFILES.validate_python(body["profiles"]),
        _EPISODES.validate_python(body["episodes"]),
        _STATE.validate_python(body["state"]),
        _TIME.validate_python(body["clock"]),
        int(body["next_step"]),
        int(body["next_id"]),
        _RANDOM_STATE.validate_python(body["random_state"]),
        _SPATIAL.validate_python(body["spatial"]),
    )
