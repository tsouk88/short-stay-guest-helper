CREATE EXTENSION IF NOT EXISTS vector;
CREATE TABLE chunks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    property_id TEXT NOT NULL,
    section TEXT NOT NULL,
    body TEXT NOT NULL,
    embedding  vector(768) NOT NULL
);