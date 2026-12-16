BEGIN;
ALTER TABLE telegram_chats ADD COLUMN host_until timestamptz;
ALTER TABLE messages ADD COLUMN host_mode boolean NOT NULL DEFAULT false;
COMMIT;