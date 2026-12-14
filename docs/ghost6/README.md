# Ghost6 intelligence infrastructure: production readiness

Verdict on 2026-12-14: **NOT production ready.** The software is built and tested; continuity between
GitHub and Render has never happened, and that cannot be proven from the cloud machine. Live report:
`research/ghost6_state/health/HEALTH.md` (machine-readable `health.json`, or `python -m ghost6 health`).

## Documents

| What | Where |
|---|---|
| Audit, dependency graph, disconnection points, 11 baseline failures, PR 286/288/290/291/292/293 review | `docs/ghost6/AUDIT.md` |
| GraphQL schema | `ghost6/gql/schema.graphql` |
| Resolver inventory, example queries, Grok contract, PR 292 contract | `docs/ghost6/GRAPHQL.md` |
| Consumption manifest + orphan report | `docs/ghost6/intelligence_manifest.json` (`python -m ghost6 manifest`) |
| Native lesson verification (14 fields x 54 lessons) | `docs/ghost6/lesson_verification.json` |
| Film intake schema and trust model | `docs/ghost6/FILM_INTAKE.md`, `ghost6/film_submission.schema.json` |
| Persistence receipts (append-only journal) | `research/ghost6_state/journal/` |

## Verified here (with evidence)

* Memory: append-only journal, content-hash dedupe, torn-write repair, SQLite index rebuildable from the
  journal, backup/restore with checksums, concurrent writers (threads + processes), migrations, PIT queries.
  `ghost6/tests/test_memory.py`.
* Leases (file + git CAS), durable jobs with idempotency, backoff, dead letter, missing-credential parking,
  stalled recovery, deadlines, film failure never blocks grading. `ghost6/tests/test_jobs_leases.py`.
* Mandatory recall on `sim_v7.cli run`, `sim.sunday_slate_engine`, `rico_slips.generate`, the GraphQL
  preflight and the scheduled pregame job; every slot type (TNF, MNF, Saturday, holiday, international,
  playoffs) tested. Stale or missing inputs return BLOCKED/RESEARCH_ONLY receipts, never a silent pass.
  `ghost6/tests/test_recall.py`.
* Saints lesson (PR 291) ingested as external, quarantined, numeric weight 0, with the corrected
  distinction (WR3-by-role leak does not hold; top-2 WR squeeze + share to TE/RB does, broke wk13-14),
  re-verified against gamebooks and nflverse pbp; mandatory in recall for the next Saints game (2026_15_NO_TB).
* GraphQL auth, roles, rate limits, depth/complexity limits, batching, pagination, errors, PIT guard.
  `ghost6/tests/test_graphql.py`.
* Film submissions reconciled against official pbp; injected instructions quarantined.
  `ghost6/tests/test_film_continuity.py`.
* Bug fixed: `sunday/jobs.py` claim race (two workers could both claim one job).
  `ghost6/tests/test_sunday_jobs_claim.py` fails before the fix and passes after.

## Not verified (and why)

* **GitHub<->Render continuity.** No `data/learning-state` branch exists and no Render marker has ever
  arrived. Simulated markers (`GHOST6_SIMULATION=1`) never count.
* **Native lessons:** 0 of 54 carry all 14 fields. All 54 lack source play ids and a link to the
  forecast they came from; 34 have a sign conflict between `weight` and `gradient_weight`; 3 active
  lessons have no activation timeline. This is a Codex-owned ledger, so it is reported, not rewritten.
* **Wk14 learning:** 14 final games are not graded in the native ledger yet (PR 292's watcher does that once merged).
* **Film:** no Ghost6 visual processing; YouTube blocks the cloud machine. External notes stay labeled external.

## What Rico must configure

1. **Render cron** (the service running `tools/persist_learning_state.sh`): env var `LEARNING_STATE_TOKEN` =
   a fine-grained GitHub token for `GhostPapii21/nfl-matchup-database` with **Contents: Read and write**.
   Also set `GHOST6_WRITER_ID=render` and add a step `python -m ghost6 continuity-marker` after the persist.
2. **GitHub Actions secrets:** `YOUTUBE_API_KEY`, `GEMINI_API_KEY` (film), and a real `ODDS_API_KEY`
   in any environment that pulls odds outside Actions.
3. **GraphQL tokens** (only when serving outside the machine): `GHOST6_GRAPHQL_TOKENS` holding sha256
   hashes, e.g. `{"<sha256 of token>": {"principal": "grok", "roles": ["reader"]}}`. Never the raw token.
4. Run the `ghost6-reliability` workflow once by hand. After both a GitHub Actions marker and a Render
   marker are in the journal, `python -m ghost6 health` reports continuity VERIFIED.
