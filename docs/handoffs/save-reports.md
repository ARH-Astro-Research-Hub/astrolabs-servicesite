# Saved reports, PDF fix, grounded evidence, error logging

Branch: `claude/save-reports`.

## Changes
- Reports are stored in a new `reports` table (`migrations/005_reports.sql`) and removed with
  their profile. A saved report is reused until the running Antardasha changes.
- Receipts are restricted to dossier lines in the OpenAI schema and checked on the server.
  The dossier now states one fact per line.
- PDF rewritten: separate sections, evidence under each finding, calculated BAV/SAV table.
- Provider, database and OpenAI failures are logged without exception messages.
- `tests/test_reports.py` and the Postgres test were stale and are rewritten/updated.
- `POST /api/v1/reports` responses gain `created_at`.

## Checks
- Backend tests pass. The opt-in Postgres test passed against a temporary local server with
  migrations 001-005 applied.
- Sample PDF with made-up findings inspected.
- No live OpenAI call was made, so the restricted schema is not yet verified against OpenAI.

## Deploy order
Apply migration 005 to the database, then deploy the backend. Without the table, report
requests return 503 before OpenAI is called; other pages are unaffected.

## Manual test
1. Open Life Map on a profile and note the headline.
2. Reload and open it again: same report, returned at once.
3. Restart or redeploy the backend and open it again: same report.
4. Download the PDF and check the Ashtakavarga table and the evidence lines.

## Remaining
Rate limits are still in memory. No alerting or CI. Interpretation wording is not verified.
