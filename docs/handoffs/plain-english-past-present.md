# Plain-English report: past and present, with feedback

Branch: `feat/plain-english-past-present`.

## Changes
- Playbook bans astrology terms in prose; the server checks, asks for one rewrite, then fails.
- Payload: `past_validations` (2-3) and `present_chapter` replace `retroactive_check` and
  `timing_outlook`. `REPORT_VERSION` 4, so earlier saved reports are regenerated on next open.
- Dossier lists past Antardashas from the last four years and no upcoming ones.
- Ratings stored in `report_feedback` (`migrations/006_report_feedback.sql`).
- Report page: ratings per checkpoint, "Life Chapters" dates with upcoming readings locked,
  technical widgets in a collapsed section. Momentum curve removed.
- PDF: prose first, receipts and the bindu table in an appendix.

## Checks
- Backend tests and the opt-in Postgres test (migrations 001-006) pass.
- Frontend typecheck and build pass; checked in a browser at 1280 and 375 px with mock data.
- No live OpenAI call, so the new playbook's output quality is unverified.

## Deploy order
Migration 006, then backend and website together (the page and API shape change together).

## Read feedback
    SELECT r.created_at, f.checkpoint, f.rating FROM report_feedback f
    JOIN reports r ON r.id = f.report_id ORDER BY r.created_at;

## Remaining
- The jargon check is a word list; it cannot catch every technical phrase.
- "Unlock what's ahead" only says coming soon; the paid report does not exist.
- The separate Birth chart, Dasha timeline and Ashtakavarga pages still use technical terms.
- Deleting a profile or report will also delete its ratings.

## Follow-up: every report failed with HTTP 400 (`fix/report-schema-ref`)

`present_chapter` had a description beside its `$ref`, which OpenAI's strict structured
output rejects. The mocked provider could not catch it; a schema test now does, and the
log carries OpenAI's error `code` and `param`. Failed attempts still count towards the
hourly limit (4 per user); a restart or deploy resets it.

Manual check after deploy: open a Life Map for an existing profile and confirm a report
appears. Not yet confirmed against the real API.
