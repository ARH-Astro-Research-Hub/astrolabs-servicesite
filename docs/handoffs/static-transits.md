# Static Saturn and Jupiter transits

Branch: `feat/static-ju-sa-transits`.

## Changes
- `scripts/build_transit_table.py` and its output `app/data/transits_ju_sa_1950_2099.json`
  (362 intervals, VedAstro `AllPlanetLongitude`, Lahiri).
- `app/services/transits.py`: `get_transit_chapters`.
- The dossier ends with a transit section; reports can cite its lines.
- No schema, route or frontend change.

## Additions beyond the task
- Weeks ending within 0.25 degrees of a sign boundary are sampled daily.
- No chapters are returned for a chart calculated with another ayanamsa.

## Checks
- Backend tests and the opt-in Postgres test pass, including contiguity of the table and
  three known ingress dates.

## Manual check
Compare ingress dates with Jagannatha Hora set to Lahiri. Table dates are UTC, so a
crossing late in the UTC day shows one day later in India.

## Note
Reports saved before this change do not mention transits; they are replaced when the
Antardasha changes.
