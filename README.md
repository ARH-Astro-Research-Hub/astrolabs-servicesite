# astrolabs-servicesite

Monorepo with a FastAPI backend, PostgreSQL chart cache, and a Next.js chart workspace.

## Configuration

The root `config.json` contains only:

```json
{"ayanamsa": "Lahiri"}
```

FastAPI reads and validates it at startup and calls `Calculate.SetAyanamsa` once.
All chart calculations use that setting. Restart the backend after changing it.
Request-level overrides are rejected. Deploy `config.json` with the repository
layout intact. The API key and database URL are environment variables, not JSON settings.

## Backend and database

Requires Python 3.10+, [uv](https://docs.astral.sh/uv/), and PostgreSQL.
For local development, from the repository root:

```bash
docker compose up -d postgres
cd backend
uv sync --locked
cp .env.example .env
uv run uvicorn app.main:app --reload --port 8000 --env-file .env
```

Compose initializes the schema on the first startup of an empty
volume. For a new PostgreSQL database, apply the numbered SQL migrations in order, or initialize it using:

```bash
cd backend
# Set DATABASE_URL in your shell first; this command does not load .env.
uv run python -m scripts.init_db
```

Set `VEDASTRO_API_KEY` in `backend/.env` for subscriber access; otherwise the SDK
uses `FreeAPIUser`. The SDK requires internet access, has a 45-second timeout per
call, and runs in FastAPI's thread pool. Automatic SDK updates are disabled.
Missing database configuration returns 503 on cached endpoints. Saved profiles
and reports require a signed-in account.

Interactive docs (off when `ASTRA_HTTPS_ONLY=1`): http://localhost:8000/docs. Hello world: http://localhost:8000/.

## Local development with Render Postgres

Docker is optional. The local FastAPI backend can connect directly to a Render
development database using its **External Database URL**. The internal URL is for
Render-hosted services on the private network.

1. Create a Postgres database in the Render dashboard, or select an existing
   development database.
2. In its Connect menu, copy the External Database URL into `backend/.env` as
   `DATABASE_URL`. Keep credentials in `.env`, which Git ignores. Append
   `?sslmode=require` (or `&sslmode=require` if the URL already has a query).
3. If external access is restricted, allow your current public IP address in
   Render's database networking settings.
4. Initialize the tables on the new development database, then run FastAPI:

```bash
cd backend
uv run --env-file .env python -m scripts.init_db
uv run uvicorn app.main:app --reload --port 8000 --env-file .env
```

The backend accepts Render's `postgresql://` URL and selects the psycopg driver
automatically. No local Postgres service or Docker container is needed. Use a
separate development database because local requests write chart-cache records.
Render's Free Postgres instances currently expire after 30 days; choose a paid
instance if you want this development data to persist beyond that period.

Provider documentation: https://render.com/docs/postgresql-creating-connecting
and https://render.com/docs/free#free-postgres.

## Controllers

| Method | Path | Operation | Response |
| --- | --- | --- | --- |
| POST | `/api/v1/astrology/birthchart` | GetBirthchart | Complete `ChartData` |
| POST | `/api/v1/astrology/ashtakavarga` | GetAshtagavarga | Seven BAV rows and SAV |
| POST | `/api/v1/astrology/ashtakavarga/{planet}` | GetAshagavargaPerPlanet | One BAV row |

| POST | `/api/v1/astrology/dasha` | GetDasha | Vimshottari dasha tree |
| POST | `/api/v1/profiles` | Create profile | Saved profile summary |
| GET | `/api/v1/profiles` | List profiles | Profile summaries, newest first |
| GET | `/api/v1/profiles/{profile_id}` | Get profile | Profile and cached chart |
| POST | `/api/v1/reports` | Create report | AI natal overview |
| POST | `/api/v1/reports/pdf` | Download report | PDF attachment for the selected profile and optional report ID |

The astrology endpoints require a signed-in session cookie and accept the same birth details. Per-planet BAV supports Sun, Moon, Mars,
Mercury, Jupiter, Venus, and Saturn; Rahu and Ketu are rejected.

```bash
curl -X POST http://localhost:8000/api/v1/astrology/birthchart \
  -b 'astra_session=<value of your session cookie>' \
  -H 'Content-Type: application/json' \
  -d '{
    "birth_date": "1992-10-25",
    "birth_time": "14:30",
    "timezone_offset": "+05:30",
    "latitude": 19.0760,
    "longitude": 72.8777,
    "location_name": "Mumbai"
  }'
```

Use `YYYY-MM-DD`, local 24-hour `HH:MM`, decimal-degree coordinates, and the UTC
offset applicable at birth, including daylight saving. Invalid requests return
422, provider failures 502, provider timeouts 504, and database failures 503.
Responses wrap data with `input_hash` and `ayanamsa`.

`ChartData` contains lagna, twelve body positions keyed by name (nine traditional grahas plus Uranus, Neptune, and Pluto), houses keyed by
1–12, the three-level Vimshottari dasha tree, BAV, and SAV. House membership and
rashi/lords use D1 whole-sign counting from Lagna. `cusp_longitude` retains the
provider's actual bhava middle, which can differ from the whole-sign midpoint.
Lagna nakshatra and pada are derived from its sidereal longitude. Planet nakshatra,
pada, retrograde state, and longitude are parsed from provider data. BAV/SAV arrays
start with Aries. Validation checks 12 signs, seven BAV planets, and SAV = summed
BAV per sign, totaling 337.

## Saved profiles and AI reports

Create an account or sign in with email and password at the frontend root.
Authentication uses Argon2 password hashes and revocable, seven-day HTTP-only
session cookies. The API provides `POST /api/v1/auth/register`, `/login`,
and `/logout` under the same prefix. Users can read only their own profiles.
Existing development profiles retain their original owner. Fresh accounts start empty.

On databases that already have the chart schema, apply
`backend/migrations/002_accounts.sql` once. Then apply
`backend/migrations/003_profile_birth_details.sql` before starting this version; `init_db`
does not add columns to existing tables.

For Sign in with Google, apply `backend/migrations/004_google_accounts.sql` once. Create
an OAuth web client in Google Cloud with `http://localhost:3000` (and your deployed origin)
as authorised JavaScript origins. Set its client ID as `GOOGLE_CLIENT_ID` in `backend/.env`
and `NEXT_PUBLIC_GOOGLE_CLIENT_ID` in `frontend/.env.local`, then restart both. The first
Google sign-in to an existing password account removes that password. The additive
`uv run --env-file .env python -m scripts.init_db` also creates the missing tables.

To save a chart, send `{"label":"Self","birth":{...}}` to
`POST /api/v1/profiles`, using the same birth fields as above. Profile labels
are unique per owner with no profile-count cap. The response includes the
`profile_id` for loading the full saved chart or requesting a report.

Dasha, Ashtakavarga, and full charts share one calculation row per input hash.
A request can populate the Dasha or Ashtakavarga section independently.
Saving a profile completes any missing sections before committing the profile.

Set `OPENAI_API_KEY` in the private `backend/.env` after runtime usage is approved;
`OPENAI_MODEL` is optional. The API sends the chart dossier with `store: false`.
The dossier excludes profile identifiers, labels, birth date and time, and coordinates.
[OpenAI Structured Outputs](https://developers.openai.com/api/docs/guides/structured-outputs)

Apply `backend/migrations/005_reports.sql` and `006_report_feedback.sql` once before starting
this version.

Send `{"profile_id":"<saved profile UUID>","report_type":"natal_overview"}`
to `POST /api/v1/reports`. The first request generates and saves the report; later
requests return the saved one, including after a restart. A new report is generated
once the running Antardasha has changed. Each finding lists `receipts`, which can only
be lines of the chart dossier. This checks the cited facts, not the wording of the
interpretation. Report prose must be free of astrology terms; the server asks for one
rewrite if any appear, and fails the report if they remain. The free report covers past
checkpoints and the present, not forecasts. Readers rate each checkpoint with
`POST /api/v1/reports/feedback` (`checkpoint` from 0, `rating` of `spot_on`, `partially`
or `missed`). Send the same payload with `report_id` to `POST /api/v1/reports/pdf`
to download that report. An unknown ID returns 404.

Generation is capped at four per owner and 24 globally in a rolling hour, with at most
four at once. These limits are held in memory, so run one worker.

## Saturn and Jupiter transits

`backend/app/data/transits_ju_sa_1950_2099.json` holds Lahiri sign intervals from
VedAstro for 1950-2099. Dates are UTC; an interval ends on the day the next begins,
and each planet's first and last intervals are cut off by the table's range. The
report dossier lists the last four years up to today, with no live calls.
To rebuild it (about 10,000 VedAstro calls, around two hours), from `backend/`:
`uv run --env-file .env python -m scripts.build_transit_table --cache /tmp/samples.json`

## SDK compatibility and call counts

The installed SDK and live service were inspected before implementing parsers:

- `AllPlanetLongitude` returns all nine grahas' sidereal longitudes in one call.
  Sign, nakshatra, pada and whole-sign house are derived locally.
- `EphemerisPositions` supplies speeds for the seven moving grahas and the outer
  bodies. Rahu and Ketu carry no speed or retrograde flag.
- `HouseName.All` is absent; `AllHouseLongitudes` supplies all house cusps in one call.
- `DasaAtRange` is absent; `DasaForLife(..., "VimshottariJanma", depth=3)` returns
  the supported full-life schedule. Period IDs and parent IDs are rebuilt into a
  tree. Its `Fixed360Days` convention spans 120 × 360 days, rather than 120 calendar
  years. Offset-aware timestamps are retained at Python microsecond precision.
- BAV: `BhinnashtakavargaChart`, parsing each planet's `Rows`.
- SAV: the per-sign sum of the seven BAV rows.

A cold complete chart uses **6 SDK calls**: planet longitudes, house longitudes,
ephemeris, ayanamsa, dasha and BAV. A cold Ashtakavarga or per-planet request uses
1 call and caches all seven rows. Existing cached sections are reused. Cache hits
use no SDK calls. Charts cached as version 2 keep their stored values, including
declination, which version 3 charts leave empty.

Captured sample responses and `backend/scripts/inspect_vedastro.py` document the
actual provider shapes. That script uses fictional example birth inputs and skips
already captured files. Run manually from `backend/` with
`uv run python -m scripts.inspect_vedastro`.

### Outer planets

Uranus, Neptune, and Pluto are included under `data.planets` and in each
house's planet list, with the same fields as the traditional grahas.
Dasha and seven-planet BAV/SAV retain their traditional planet sets.

The SDK's `PlanetName` enum lacks the three outer bodies, but its generic
`Calculate.call("EphemerisPositions", ...)` supports them in one request. Live
verification confirmed ecliptic, geocentric, tropical longitudes and longitudinal
speeds. We subtract `Calculate.AyanamsaDegree(birth_time)` using the configured
ayanamsa and wrap to 0–360 degrees. Rashi, nakshatra, pada, and whole-sign house
are derived from the resulting sidereal longitude. Retrograde follows the sign
of the returned tropical longitudinal speed. Unexpected coordinate conventions
or missing bodies fail validation instead of producing a partial chart.

Calculation version 2 changes the cache hash, so old nine-graha entries cannot
satisfy requests for the expanded chart. No database schema change is needed.
There is no inclusion toggle yet; consumers can choose which bodies to display.

## PostgreSQL entities and caching

The application uses these tables:

- `users`: UUID identity for profile ownership.
- `credentials` and `login_sessions`: password hashes and expiring account sessions.
- `profiles`: user ID, profile name, and calculation reference. Any number of named
  profiles can share one calculation; names are unique within a user.
- `chart_calculations`: unique `input_hash`, canonical inputs, ayanamsa, and separate
  JSONB columns for `lagna`, `planets`, `houses`, `dasha_tree`, `bav`, and `sav`.

The SHA-256 cache key includes the UTC birth instant, coordinates, startup ayanamsa,
and calculation version. It excludes profile/location labels. Equivalent UTC
offsets normalize to the same instant. A unique constraint, conflict-safe insert,
and row lock serialize cache fills across workers. Failed calculations roll back;
partial Ashtakavarga records can later be completed into full charts.

Individual sections can be queried without loading the rest:

```sql
SELECT planets -> 'Sun' FROM chart_calculations WHERE input_hash = :input_hash;
SELECT dasha_tree FROM chart_calculations WHERE input_hash = :input_hash;
SELECT bav -> 'Sun', sav FROM chart_calculations WHERE input_hash = :input_hash;
```

Code locations: `backend/app/controllers/{birthchart,ashtakavarga}/`,
`backend/app/services/{birthchart,ashtakavarga}/`, `backend/app/repositories/`,
and `backend/app/models/`. Database setup is explicit; startup does not create tables.

## Verification

From `backend/`:

```bash
uv run --locked python -m pytest -q
```

Tests cover captured-response parsers, SDK call counts, startup configuration,
cache reuse, canonical hash identity, controller validation, sanitized provider
errors, and PostgreSQL schema compilation. Database transactions and row-lock
concurrency require a running PostgreSQL instance and are not covered by these
unit tests.

Manual integration verification against the Render development database passed:
TLS connection, creation of all three tables, temporary read/write operations,
a complete 12-body chart persisted through the birth-chart controller, a repeat
request served from PostgreSQL without recalculation, and both Ashtakavarga
controllers reading the cached sections. Row-lock concurrency has not yet been
exercised. The connection URL stays in the ignored `backend/.env` file.

With an initialized development Render database, run the optional integration test:

```bash
ASTROLABS_TEST_POSTGRES=1 uv run --locked --env-file .env python -m pytest -q
```

It uses real PostgreSQL transactions and simulated provider responses to verify
partial-cache reuse, saving 11 profiles, ownership checks, and AI report
handling. Test data rolls back after the run.

## Frontend

Requires Node.js 20.9+ and npm. From the repository root:

```bash
npm ci
npm run dev:frontend
```

Visit http://localhost:3000. Next.js forwards `/api/v1` to FastAPI at
`http://127.0.0.1:8000`. Set `ASTROLABS_API_URL` before starting development or
building for a different API host. For an HTTPS deployment, set
`ASTRA_HTTPS_ONLY=1` in the backend environment.

After sign-in, add a named profile with the local birth date and time. The
birthplace search uses [Open-Meteo Geocoding](https://open-meteo.com/en/docs/geocoding-api)
with GeoNames data. Only the city search goes to the provider. The backend uses
the selected place's IANA time zone to resolve the UTC offset on the birth date,
including daylight saving. Manual coordinates and UTC offset are available.
The services screen links to Birth chart, Dasha timeline and Ashtakavarga, and
downloads a AI natal overview as a PDF.
Configure the report provider in the backend environment to enable live generation.

```bash
npm run typecheck
npm run build
npm run start --workspace frontend
```
