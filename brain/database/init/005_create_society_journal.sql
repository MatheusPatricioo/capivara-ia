-- The journal of each garden world, to replay it and fork it: a checkpoint (the whole
-- state) each time the brain starts the world, every event the world sent and every answer
-- the older brain gave the mother, in the order they happened (seq). Rows are only added.
-- No foreign key: a world's journal starts before its first save.

CREATE TABLE IF NOT EXISTS society_journal (
    seq      BIGINT GENERATED ALWAYS AS IDENTITY,
    world_id TEXT NOT NULL,
    kind     TEXT NOT NULL CHECK (kind IN ('checkpoint', 'event', 'past_answer')),
    body     JSONB NOT NULL,
    PRIMARY KEY (world_id, seq)
);
