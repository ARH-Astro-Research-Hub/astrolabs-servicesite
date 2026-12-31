-- Reader ratings of past checkpoints. Removed with their report.
BEGIN;
CREATE TABLE IF NOT EXISTS report_feedback (
    report_id uuid NOT NULL REFERENCES reports (id) ON DELETE CASCADE,
    checkpoint integer NOT NULL,
    rating varchar(16) NOT NULL CHECK (rating IN ('spot_on', 'partially', 'missed')),
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (report_id, checkpoint)
);
COMMIT;
