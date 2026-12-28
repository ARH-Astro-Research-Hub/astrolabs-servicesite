# Sign-in and register redesign

Branch `claude/auth-redesign`, stacked on `claude/life-map-report` (PR #17) for the design tokens and fonts.

## Changes
`frontend/app/page.tsx` restyled; old `.login` CSS removed. Auth calls and validation unchanged. `public/saturn.webp` is now unused but kept.

## Checks
Build and typecheck pass. Against a mock API: login posts to `/api/v1/auth/login` and shows the error text; register posts to `/api/v1/auth/register`. Not run against the real backend.

## Manual steps
Sign out, try a wrong password, sign in, then create a new account with a 12+ character password.
