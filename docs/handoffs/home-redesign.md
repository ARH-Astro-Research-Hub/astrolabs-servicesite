# Main page redesign

Branch `claude/home-redesign`. Includes the sign-in redesign (PR #18), which merged into `claude/life-map-report` after PR #17 and so had not reached `main`.

## Changes
- `/services` and `/services/new-profile` render the new `frontend/app/ui/home.tsx`: header, profile cards, new-profile drawer, report below the cards. Other service pages are unchanged and linked from each card.
- Open Life Map requests the report immediately (an OpenAI call unless cached).
- Owner-approved: profiles now store local birth date, time and place. New nullable columns and optional API fields; calculations are unaffected.

## Deploy order (required)
Apply `backend/migrations/003_profile_birth_details.sql` before starting this backend, or profile requests will fail. Profiles saved earlier show no birth details.

## Checks
- `npm run build`, `npm run typecheck` pass.
- Backend: 53 passed, 1 skipped, excluding `tests/test_reports.py`, which fails to import on `main` too.
- Migrations applied to a throwaway PostgreSQL. `test_postgres_profiles.py` passed the new birth-detail assertions, then failed at its report step, which still mocks the old report format.
- Page flows checked against a mock API, not the real backend.

## Manual steps
1. `psql "$DATABASE_URL" -f backend/migrations/003_profile_birth_details.sql`, restart the backend.
2. Add a profile from the drawer and check the card's date, time and place.
3. Open Life Map, then each chart link, then Log out.

## Follow-ups on this branch
- Profile card chart links are buttons.
- The report model receives readable dates (`REPORT_VERSION` 3); restart the backend and regenerate reports.
- Birth chart (North/South Indian toggle), Dasha timeline and Ashtakavarga pages redesigned, with `ui/site-header.tsx` shared with the main page. Old `style.css` class rules and `ui/icons.tsx` removed.
- Manual check: from a profile card open each chart page, toggle North/South, expand a Dasha period, switch to a BAV table.
