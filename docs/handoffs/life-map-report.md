# Life Map report reader

Branch `claude/life-map-report`. Frontend only; no API or backend changes.

## Changes
- Natal report reader rebuilt to the Life Map design with five SVG widgets, fed by `GET /api/v1/profiles/{id}` and `POST /api/v1/reports`.
- Tailwind v4 added (build-time only) without global preflight; existing `style.css` rules moved into the base layer. Fonts load through `next/font/google`, so the build needs network access.

## Convention approved by the owner (2026-12-27)
`score = min(100, round(50 * bindus / (table total / 12)))`; 50 is the average sign. See `frontend/app/ui/report-data.ts`.
The momentum curve applies it to the SAV of the sign holding each Antardasha lord. SAV scores cluster near 50, so the curve can look nearly flat.

## Differences from the reference
- No invented text: chapter theme names, per-house notes and money conclusions are replaced by placements and scores.
- Strong/weak thresholds follow the playbook (SAV >= 30 / <= 25).
- Feedback buttons are not saved (no endpoint). The upsell button says "coming soon".
- `timing_outlook` entries are matched to Antardashas by order, and shown only if the window names that lord.

## Checks
`npm run build` and `npm run typecheck` pass. Score function spot-checked. Desktop and mobile screenshots and widget clicks verified against a mock API; no real backend or OpenAI call was made.

## Manual steps
1. Run the backend and `npm run dev:frontend` after `npm install`.
2. Open Your services, choose a profile, select Generate free report (uses OpenAI).
3. Click a curve node, All 12, a Kundli house, a timeline segment, View chart notes, and download the PDF.
4. Compare the SAV values with the Ashtakavarga page.
