CREATE TABLE telegram_chats (
    chat_id BIGINT PRIMARY KEY,
    property_id TEXT NOT NULL,
    started_at timestamptz DEFAULT NOW()
);