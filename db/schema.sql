CREATE TABLE messages(
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    channel TEXT NOT NULL,
    external_id TEXT NOT NULL,
    sender_ref TEXT NOT NULL,
    property_id TEXT NOT NULL,
    recipient_ref TEXT,
    body TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'received',
    created_at timestamptz NOT NULL DEFAULT NOW(),
    UNIQUE (channel, external_id)
);