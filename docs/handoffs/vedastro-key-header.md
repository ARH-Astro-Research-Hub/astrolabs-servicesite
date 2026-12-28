# VedAstro key header

Branch: `claude/vedastro-key-header`.

VedAstro ignores the API key the SDK puts in the request body and applied free-tier
limits to a paid key. `app/services/vedastro_client.py` now also sends it as `x-api-key`.

After merge and deploy, set `VEDASTRO_MIN_INTERVAL_SECONDS=0.25` on `astra-api`
(it is 3.1 until then). Do not lower it before the deploy.

Manual check: create two new birth profiles one after the other; both should save.
