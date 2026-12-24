# SIM V7 personnel snapshot contract

Status: research infrastructure only. This module does not fetch, reconcile, or
infer player facts, and no engine consumes it yet. Production projection
readiness remains unchanged.

## Schema and cutoff

`personnel.PersonnelPlayer` represents one stable player identifier in one
team snapshot. `team_id` is the repository's stable team code and `player_id`
must be a stable provider identifier (for example, GSIS ID), never a display
name. Names can change without creating a new player identity. Every populated
fact must have a matching `Evidence` row. Evidence includes an HTTPS source URL,
source kind, confidence, source publication time, retrieval time, and effective
time. Optional source update time and source SHA-256 are recorded separately.
All timestamps must include a timezone; supplied checksums must be 64 hexadecimal
characters.

`build_snapshot(..., as_of=...)` rejects evidence published, retrieved,
effective, or updated after the requested cutoff. This allows historical
snapshots only when the supplied evidence itself existed by that cutoff; a
current roster extract is not silently treated as historical proof. The caller
must retain the source snapshot and its checksum outside this schema if byte
level source preservation is required.

Roster state, depth chart, expected starter, official starter confirmation,
injury, practice status, official game designation, official game day inactive,
activation transaction, return status, workload class, restriction and coaching
statement are separate fields. `Availability` explicitly distinguishes:

* Active with full expected workload.
* Active with limited expected workload.
* Active with unknown workload.
* Expected return without confirmed active status.
* Game time decision.
* Inactive, IR, PUP, suspension, other reserve, and practice squad.

`practice_participation=full` never sets `workload_class`. Full workload needs a
separate evidence claim. An unresolved conflict is preserved in `conflicts` and
the affected normalized fact is reset to unknown/null so it cannot be consumed
as settled. A resolved conflict records its evidence IDs, method, and selected
value. Contradictory source claims without a conflict record fail validation.

## Invalidation and use

Snapshot and player fingerprints are deterministic SHA-256 values over
canonicalized JSON. Artifacts can store `snapshot.fingerprint` for whole-slate
dependencies, or `snapshot.dependency_fingerprint(player_ids)` for scoped
dependencies. On an input change, compare via `artifact_is_current`; a changed
fingerprint requires dependent artifacts to be regenerated. The ledger does not
yet trigger invalidation in SIM V7, spatial, DOOE, or dashboard jobs.

## Source and integration gaps

This commit is schema, validation, and fingerprint logic only. No new source was
queried and no player rows were ingested. Current official roster, depth chart,
transaction, injury/practice reports, game-day inactives, and coaching reports
must be acquired by a separate authorized collector and normalized into this
contract with source-level timestamps. Full practice is not evidence of an
unrestricted workload. Conflicting reports require explicit evidence rows and
conflict metadata. The current snapshot contract is not yet wired to any
projection engine and cannot by itself resolve a starter or workload.

## Test command

From the repository root:

```sh
python -m unittest personnel.tests.test_ledger -v
```
