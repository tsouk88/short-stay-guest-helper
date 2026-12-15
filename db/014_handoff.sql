BEGIN;
ALTER TABLE messages ADD COLUMN handoff_at timestamptz , ADD COLUMN  handoff_note_delivered_at timestamptz;
ALTER TABLE messages DROP CONSTRAINT messages_decision_check;
UPDATE messages SET decision='handoff' WHERE decision='reject';
ALTER TABLE messages ADD CONSTRAINT messages_decision_check CHECK (decision IN ('approve' , 'edit' , 'handoff'));
COMMIT;