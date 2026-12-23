BEGIN;
CREATE TABLE credentials (
    user_id uuid PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    email varchar(254) NOT NULL UNIQUE,
    password_hash varchar(255) NOT NULL,
    failures integer NOT NULL DEFAULT 0,
    blocked_until timestamptz
);
CREATE TABLE login_sessions (
    token_hash varchar(64) PRIMARY KEY,
    user_id uuid NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at timestamptz NOT NULL
);
CREATE INDEX ix_login_sessions_user_id ON login_sessions(user_id);
CREATE INDEX ix_login_sessions_expires_at ON login_sessions(expires_at);
COMMIT;
