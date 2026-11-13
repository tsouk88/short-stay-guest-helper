ALTER TABLE messages ADD COLUMN claimed_at timestamptz,
ADD COLUMN attempts INT NOT NULL DEFAULT 0,
ADD COLUMN last_error TEXT;