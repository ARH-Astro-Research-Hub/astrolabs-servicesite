# Sign in with Google

Branch `claude/google-signin`, built on `claude/home-redesign` (PR #19).

## Changes
- `POST /api/v1/auth/google` verifies the Google ID token and issues the same session cookie as password login.
- Accounts live in `credentials` (not `users`); `password_hash` is now nullable (migration 004).
- Owner-approved: a first Google sign-in to an existing password account removes that password and ends its other sessions, because registration never verified the email.
- Auth page shows the Google button only when `NEXT_PUBLIC_GOOGLE_CLIENT_ID` is set.

## Setup
1. Apply `backend/migrations/004_google_accounts.sql`.
2. Google Cloud: OAuth web client with authorised JavaScript origins `http://localhost:3000`, `http://localhost`, and the deployed origin.
3. `GOOGLE_CLIENT_ID` in `backend/.env`; `NEXT_PUBLIC_GOOGLE_CLIENT_ID` (same value) in `frontend/.env.local`. Restart both.

## Checks
6 new tests in `tests/test_auth_google.py` pass; rest of suite passes except the known `test_reports.py` import failure. Migrations 001-004 apply to a throwaway PostgreSQL. Build passes. The button was rendered with a placeholder ID; a real Google sign-in has not been tried.
