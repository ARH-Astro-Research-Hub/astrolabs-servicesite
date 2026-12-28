# Protected astrology API

Branch: `claude/protect-astrology-api`.

- `/api/v1/astrology/*` now needs a signed-in session.
- `/docs`, `/redoc` and `/openapi.json` are off when `ASTRA_HTTPS_ONLY=1`.
- A VedAstro 429 is retried once if the wait fits inside the deadline.

Manual check: the live `/docs` returns 404; creating a birth profile still works.
