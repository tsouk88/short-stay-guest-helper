BEGIN;
CREATE TABLE menu_approvals (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    chat_id BIGINT NOT NULL,
    first_message_id BIGINT NOT NULL,
    message_ids BIGINT[] NOT NULL,
    dishes JSONB NOT NULL,
    status TEXT NOT NULL DEFAULT 'waiting'
        CHECK (status IN ('waiting', 'approved', 'saved', 'rejected', 'failed')),
    area TEXT,
    restaurant TEXT,
    type TEXT,
    choices JSONB,
    question_id BIGINT,
    attempts INTEGER NOT NULL DEFAULT 0,
    claimed_at timestamptz,
    last_error TEXT,
    created_at timestamptz NOT NULL DEFAULT NOW(),
    UNIQUE (chat_id, first_message_id)
);
COMMIT;
