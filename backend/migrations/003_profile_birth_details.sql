-- Display-only birth details. Nullable: profiles saved earlier have none.
BEGIN;
ALTER TABLE profiles
    ADD COLUMN IF NOT EXISTS birth_date date,
    ADD COLUMN IF NOT EXISTS birth_time varchar(5),
    ADD COLUMN IF NOT EXISTS birth_place varchar(200);
COMMIT;
