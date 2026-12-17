BEGIN;
CREATE TABLE errors (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    service TEXT NOT NULL,
    error TEXT NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    notified_at timestamptz
);
COMMIT;