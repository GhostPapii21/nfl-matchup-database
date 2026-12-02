# Independent readiness verification — 2026-12-02

Baseline reviewed: `a38fc3e304a289ca19f41545f23a3910f540930b`; current main
at PR preparation also contains the newer pregame packet commit
`7af01f02a5b38c6187e3ca485d6b447872f044ff`.

`evaluation/readiness.py` derives the count from live protocol status and checks
unique game identity, locked input hashes, lock-before-kickoff time, score and
game identity, official gamebook totals/checksums, and the corresponding final
nflverse result. The current evidence validates 19 unique games from Weeks
10–12. The previous test expectation of 14 was stale; it omitted five valid
Week 12 games.

Verification executed:

```sh
/private/tmp/nfl-simv7-test-venv/bin/python -m pytest -q evaluation/tests/test_readiness.py
```

Result: `10 passed in 92.77s`. Synthetic regressions cover stale evaluation
rows, duplicate locks, post-kickoff locks, changed input hashes and unsupported
outcome evidence. The live derivation rejects those cases rather than counting
them. No readiness criteria were relaxed. `projection_ready` remains false.
