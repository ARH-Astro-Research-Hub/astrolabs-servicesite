# Fewer VedAstro calls

Branch: `claude/fewer-vedastro-calls` (includes `claude/protect-astrology-api`; merge that first).

A new chart takes 6 calls instead of 15. Cache version is 3; saved profiles keep
their version 2 charts. New charts use one nakshatra spelling and leave declination
and Rahu/Ketu speed empty.

Compared with the old per-planet method on five made-up births: longitude, sign,
pada, house, retrograde, speed and SAV matched; only spellings differed.

Manual check: create a profile with birth details you know and compare the birth
chart with your reference.
