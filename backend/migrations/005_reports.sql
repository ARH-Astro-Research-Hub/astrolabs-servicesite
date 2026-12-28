-- Saved AI reports. Removed with their profile.
BEGIN;
CREATE TABLE IF NOT EXISTS reports (
    id uuid PRIMARY KEY,
    profile_id uuid NOT NULL REFERENCES profiles (id) ON DELETE CASCADE,
    report_type varchar(64) NOT NULL,
    input_hash varchar(64) NOT NULL,
    version integer NOT NULL,
    model varchar(128) NOT NULL,
    document jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_reports_profile_id ON reports (profile_id);
COMMIT;
