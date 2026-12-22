-- The garden society's state, so its agents wake up with their history after a restart.
-- One row per world (its clock, places, fence, the loop's counters and random state), one
-- per agent (its living profile: beliefs, relations, goals, feelings, plan and the log of
-- their changes) and one per memory. Memories never change once lived: they are only
-- added, in the order they were lived (seq). The JSONL audit log stays the record of what
-- happened; these tables are the state. world_id leaves room for a copy of a world later.

CREATE TABLE IF NOT EXISTS society_worlds (
    world_id   TEXT PRIMARY KEY,
    day        INTEGER NOT NULL CHECK (day >= 1),
    minute     INTEGER NOT NULL CHECK (minute >= 0 AND minute < 1440),
    state      JSONB NOT NULL,
    loop_state JSONB NOT NULL,
    saved_at   TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS society_agents (
    world_id TEXT NOT NULL REFERENCES society_worlds (world_id) ON DELETE CASCADE,
    agent_id TEXT NOT NULL,
    profile  JSONB NOT NULL,
    PRIMARY KEY (world_id, agent_id)
);

CREATE TABLE IF NOT EXISTS society_memories (
    seq          BIGINT GENERATED ALWAYS AS IDENTITY,
    world_id     TEXT NOT NULL REFERENCES society_worlds (world_id) ON DELETE CASCADE,
    episode_id   TEXT NOT NULL,
    owner        TEXT NOT NULL,
    kind         TEXT NOT NULL,
    summary      TEXT NOT NULL,
    participants TEXT[] NOT NULL,
    place        TEXT NOT NULL,
    day          INTEGER NOT NULL,
    minute       INTEGER NOT NULL,
    importance   DOUBLE PRECISION NOT NULL,
    emotion      TEXT NOT NULL,
    source       TEXT NOT NULL,
    confidence   DOUBLE PRECISION NOT NULL,
    source_agent TEXT NOT NULL,
    links        TEXT[] NOT NULL,
    PRIMARY KEY (world_id, episode_id)
);

CREATE INDEX IF NOT EXISTS society_memories_by_owner ON society_memories (world_id, owner, seq);
