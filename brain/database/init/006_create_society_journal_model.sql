-- The journal also keeps what the local model answered (model_answer), so a world lived with
-- it replays the same. Only the allowed kinds grow: no row is changed or removed.

ALTER TABLE society_journal DROP CONSTRAINT IF EXISTS society_journal_kind_check;
ALTER TABLE society_journal ADD CONSTRAINT society_journal_kind_check
    CHECK (kind IN ('checkpoint', 'event', 'past_answer', 'model_answer'));
