-- Each garden society agent's spatial memory: the places, things and routes it knows and
-- where it has seen the others. One row per agent, rewritten as a whole on every save.
-- Only adds a table; nothing else in the database changes.

CREATE TABLE IF NOT EXISTS society_spatial (
    world_id TEXT NOT NULL REFERENCES society_worlds (world_id) ON DELETE CASCADE,
    agent_id TEXT NOT NULL,
    memory   JSONB NOT NULL,
    PRIMARY KEY (world_id, agent_id)
);