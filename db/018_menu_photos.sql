BEGIN;
CREATE TABLE menu_photos (
    chat_id BIGINT NOT NULL,
    message_id BIGINT NOT NULL,
    property_id TEXT NOT NULL,
    file_id TEXT,
    language TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'received'
        CHECK (status IN ('received', 'running', 'read', 'not_menu', 'failed')),
    attempts INTEGER NOT NULL DEFAULT 0,
    claimed_at timestamptz,
    last_error TEXT,
    dishes JSONB,
    created_at timestamptz NOT NULL DEFAULT NOW(),
    guest_sent_at timestamptz,
    host_sent_at timestamptz,
    PRIMARY KEY (chat_id, message_id)
);
COMMIT;
