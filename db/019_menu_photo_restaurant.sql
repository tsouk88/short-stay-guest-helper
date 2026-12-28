BEGIN;
ALTER TABLE menu_photos ADD COLUMN question_id BIGINT;
ALTER TABLE menu_photos ADD COLUMN restaurant TEXT;
ALTER TABLE menu_photos ADD COLUMN fully_read BOOLEAN;
COMMIT;
