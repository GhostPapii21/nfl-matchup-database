# GHOST6 learning repair

Audit 2026-12-23: durable state records 107 lessons, 9406 grades, 4344 original forecast grades (unchanged since Dec 16). NE_KC game state says STATS_LEARNING_COMPLETE but original live reads absent and film credentials missing. These are observations, not repaired status.

## Ordered implementation

1. Recover immutable pregame forecasts from archived runs; verify timestamps and hashes. Never relabel reconstructed forecasts as original. Mark unavailable originals explicitly.
2. Separate original, proxy and retrospective grades; require per-game original-grade receipts before full certification.
3. Add independent gates for ingestion, grading, mechanism evidence, durable save/readback, recall, application and effectiveness. Allow diagnostic runs but fail production certification on missing prerequisites.
4. Validate film credentials without exposing values; retry missing film evidence and retain explicit degraded status.
5. Persist both canonical board artifacts by game/run ID; validate completeness and roster identity; preserve pregame snapshots.
6. Add lesson-store integrity and freshness checks, bounded retries and last-known-good recovery; never certify stale recall as fresh.
7. Record evidence-backed QB/RB/WR/TE/defense/coaching/opportunity/error lessons with stable IDs, confidence, counterevidence, applicability and affected engines.
8. Require engine-specific recall and application receipts. Compare adjusted and frozen baseline forecasts using chronological holdouts; no automatic weight promotion without evidence.
9. Add regression tests for missing original forecasts, failed persistence, stale lessons, missing boards, duplicate lessons and partial runs. Run offline suite and verify Render execution on exact validated commit.
10. Expand navigation registry, check links and dependencies before relocating legacy files. Preserve existing paths and approved board designs.

## Acceptance

Monday NE_KC: recover and grade original forecasts or explicitly document unrecoverable evidence; film status truthful; relevant lessons recalled for HOU_PHI. All three independent 100k methods and required scenarios verified, both canonical boards persisted, continuity verified, no unsupported promotion. Each repair needs a test and production receipt. This document is a plan, not proof of completion.
