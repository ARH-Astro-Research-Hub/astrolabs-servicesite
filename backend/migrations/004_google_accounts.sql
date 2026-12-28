-- Google-only accounts have no password.
BEGIN;
ALTER TABLE credentials ALTER COLUMN password_hash DROP NOT NULL;
COMMIT;
