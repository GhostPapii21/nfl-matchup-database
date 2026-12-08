# Test results — defensive spatial refresh

Run date: 2026-11-30 (America/New_York)

- Focused module tests: 3 passed. These cover 12-zone boundary mapping, incomplete-target accounting, per-defense team attribution, checkpoint idempotence, and the explicitly non-spatial ESPN boxscore baseline.
- Project suite: `PYTHONPATH=outputs /Users/djreddwolf/.cache/codex-runtimes/codex-primary-runtime/dependencies/python/bin/python3 -m unittest discover -s outputs -p 'test_*.py' -v` — 160 tests passed in 45.134 seconds.
- Render/source-refresh integration: not completed. Attempting the authorized nflverse 2026 PBP release returned `nodename nor servname provided, or not known` from this executor. ESPN's public scoreboard endpoint was also inaccessible via the web connector, so no final-status list or current-season spatial run was created here.

The passing synthetic tests validate code behavior, not current external-source availability or a complete season dataset.
