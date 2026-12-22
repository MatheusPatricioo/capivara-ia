"""Where the garden society's state is kept between runs: in memory (tests) or in the
project's PostgreSQL (brain/database/init/003_create_society.sql).

Profiles and the world state are stored as JSON (they change as a whole); memories get a
row each, only added, never rewritten, in the order they were lived.
"""

import copy
from typing import Any, Final

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from pydantic import TypeAdapter

from src.application.society.snapshot import SocietySnapshot
from src.domain.society.episode import Episode
from src.domain.society.profile import AgentProfile
from src.domain.society.sim_time import SimTime
from src.domain.society.spatial import SpatialMemory
from src.domain.society.world_rules import WorldState

CONNECT_TIMEOUT_SECONDS: Final = 3

_PROFILE = TypeAdapter(AgentProfile)
_SPATIAL = TypeAdapter(SpatialMemory)
_STATE = TypeAdapter(WorldState)
_EPISODE = TypeAdapter(Episode)
_TIME = TypeAdapter(SimTime)
# JSON turns random.getstate()'s tuples into lists; this brings them back for setstate.
_RANDOM_STATE = TypeAdapter(tuple[int, tuple[int, ...], float | None])

UPSERT_WORLD: Final = """
    INSERT INTO society_worlds (world_id, day, minute, state, loop_state, saved_at)
    VALUES (%(world_id)s, %(day)s, %(minute)s, %(state)s, %(loop_state)s, now())
    ON CONFLICT (world_id) DO UPDATE SET
        day = EXCLUDED.day, minute = EXCLUDED.minute, state = EXCLUDED.state,
        loop_state = EXCLUDED.loop_state, saved_at = now()
"""
UPSERT_AGENT: Final = """
    INSERT INTO society_agents (world_id, agent_id, profile)
    VALUES (%(world_id)s, %(agent_id)s, %(profile)s)
    ON CONFLICT (world_id, agent_id) DO UPDATE SET profile = EXCLUDED.profile
"""
INSERT_MEMORY: Final = """
    INSERT INTO society_memories (
        world_id, episode_id, owner, kind, summary, participants, place, day, minute,
        importance, emotion, source, confidence, source_agent, links
    ) VALUES (
        %(world_id)s, %(episode_id)s, %(owner)s, %(kind)s, %(summary)s, %(participants)s,
        %(place)s, %(day)s, %(minute)s, %(importance)s, %(emotion)s, %(source)s,
        %(confidence)s, %(source_agent)s, %(links)s
    )
    ON CONFLICT (world_id, episode_id) DO NOTHING
"""
SELECT_WORLD: Final = (
    "SELECT day, minute, state, loop_state FROM society_worlds WHERE world_id = %s"
)
SELECT_AGENTS: Final = "SELECT profile FROM society_agents WHERE world_id = %s ORDER BY agent_id"
UPSERT_SPATIAL: Final = """
    INSERT INTO society_spatial (world_id, agent_id, memory)
    VALUES (%(world_id)s, %(agent_id)s, %(memory)s)
    ON CONFLICT (world_id, agent_id) DO UPDATE SET memory = EXCLUDED.memory
"""
SELECT_SPATIAL: Final = "SELECT memory FROM society_spatial WHERE world_id = %s ORDER BY agent_id"
SELECT_MEMORIES: Final = """
    SELECT episode_id, owner, summary, participants, place, day, minute, importance,
           emotion, source, confidence, source_agent, links, kind
    FROM society_memories WHERE world_id = %s ORDER BY owner, seq
"""


class InMemorySocietyStore:
    """Keeps deep copies, so later changes to the live society never leak into a save."""

    def __init__(self) -> None:
        self._worlds: dict[str, SocietySnapshot] = {}

    def load(self, world_id: str) -> SocietySnapshot | None:
        saved = self._worlds.get(world_id)
        return None if saved is None else copy.deepcopy(saved)

    def save(self, world_id: str, snapshot: SocietySnapshot) -> None:
        self._worlds[world_id] = copy.deepcopy(snapshot)


class PostgresSocietyStore:
    """One short connection per call, so a database restart costs one failed save at most.

    Raises psycopg.Error when the database is offline.
    """

    def __init__(self, conninfo: str) -> None:
        self._conninfo = conninfo
        self._saved_memories: set[tuple[str, str]] = set()

    def load(self, world_id: str) -> SocietySnapshot | None:
        with self._connect() as connection:
            world = connection.execute(SELECT_WORLD, (world_id,)).fetchone()
            if world is None:
                return None
            agents = connection.execute(SELECT_AGENTS, (world_id,)).fetchall()
            memories = connection.execute(SELECT_MEMORIES, (world_id,)).fetchall()
            spatial = connection.execute(SELECT_SPATIAL, (world_id,)).fetchall()
        episodes = [_EPISODE.validate_python({**row, "at": _clock(row)}) for row in memories]
        self._saved_memories |= {(world_id, e.episode_id) for e in episodes}
        loop_state = world["loop_state"]
        return SocietySnapshot(
            [_PROFILE.validate_python(row["profile"]) for row in agents],
            episodes,
            _STATE.validate_python(world["state"]),
            _TIME.validate_python(_clock(world)),
            int(loop_state["next_step"]),
            int(loop_state["next_id"]),
            _RANDOM_STATE.validate_python(loop_state["random_state"]),
            [_SPATIAL.validate_python(row["memory"]) for row in spatial],
        )

    def save(self, world_id: str, snapshot: SocietySnapshot) -> None:
        new_memories = [
            e for e in snapshot.episodes if (world_id, e.episode_id) not in self._saved_memories
        ]
        with self._connect() as connection, connection.transaction():
            connection.execute(UPSERT_WORLD, _world_row(world_id, snapshot))
            with connection.cursor() as cursor:
                cursor.executemany(
                    UPSERT_AGENT,
                    [
                        {
                            "world_id": world_id,
                            "agent_id": p.agent_id,
                            "profile": Jsonb(_PROFILE.dump_python(p, mode="json")),
                        }
                        for p in snapshot.profiles
                    ],
                )
                cursor.executemany(
                    UPSERT_SPATIAL,
                    [
                        {
                            "world_id": world_id,
                            "agent_id": s.owner,
                            "memory": Jsonb(_SPATIAL.dump_python(s, mode="json")),
                        }
                        for s in snapshot.spatial
                    ],
                )
                if new_memories:
                    cursor.executemany(
                        INSERT_MEMORY, [_memory_row(world_id, e) for e in new_memories]
                    )
        self._saved_memories |= {(world_id, e.episode_id) for e in new_memories}

    def _connect(self) -> psycopg.Connection[dict[str, Any]]:
        return psycopg.connect(
            self._conninfo, connect_timeout=CONNECT_TIMEOUT_SECONDS, row_factory=dict_row
        )


def _world_row(world_id: str, snapshot: SocietySnapshot) -> dict[str, object]:
    return {
        "world_id": world_id,
        "day": snapshot.clock.day,
        "minute": snapshot.clock.minute,
        "state": Jsonb(_STATE.dump_python(snapshot.state, mode="json")),
        "loop_state": Jsonb(
            {
                "next_step": snapshot.next_step,
                "next_id": snapshot.next_id,
                "random_state": snapshot.random_state,
            }
        ),
    }


def _memory_row(world_id: str, episode: Episode) -> dict[str, object]:
    return {
        "world_id": world_id,
        "episode_id": episode.episode_id,
        "owner": episode.owner,
        "kind": episode.kind.value,
        "summary": episode.summary,
        "participants": list(episode.participants),
        "place": episode.place,
        "day": episode.at.day,
        "minute": episode.at.minute,
        "importance": episode.importance,
        "emotion": episode.emotion,
        "source": episode.source.value,
        "confidence": episode.confidence,
        "source_agent": episode.source_agent,
        "links": list(episode.links),
    }


def _clock(row: dict[str, Any]) -> dict[str, int]:
    return {"day": row["day"], "minute": row["minute"]}
