BEGIN;
CREATE TABLE properties (
    property_id TEXT PRIMARY KEY,
    area TEXT NOT NULL
);
INSERT INTO properties (property_id, area) VALUES ('house-1', 'χωρα') , ('house-2', 'χωρα');
COMMIT;