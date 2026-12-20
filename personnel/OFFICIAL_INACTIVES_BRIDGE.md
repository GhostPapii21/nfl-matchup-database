# Offline official inactive scenario bridge

Use only after both clubs' official lists have been independently verified and retained with their expected SHA-256. The bridge validates the existing Phase 15 record, not the underlying HTML parser or source authenticity; do not use hashes computed over unreviewed or stale data as a trust substitute. The repository source checks are not proof that an arbitrary JSON document was actually fetched from the article.

Prepare an independently verified, same-game roster envelope: `{"schema":"nfl-same-game-roster/1","game_id":"2026_15_SEA_PHI","kickoff_utc":"<same as official packet>","snapshot":<canonical PersonnelSnapshot.to_dict()>}`. Source timestamps and conflicts are preserved and verified by the existing canonical adapter. Use published names with authoritative GSIS IDs; no fuzzy matches or guessed replacements. If a QB appears on the official list, independent active-starter confirmation must exist in the roster ledger; the bridge does not apply a QB override. If earlier evidence directly contradicts current status, reconcile it before retrying rather than removing evidence. Roster snapshot freshness is capped at 24 hours; stored status is never assumed merely from absence on an inactive list.

```sh
python -m personnel.official_inactives_bridge --game "$GAME" --as-of "$AS_OF" --kickoff "$KICKOFF" \
  --roster-path "$VERIFIED_ROSTER" --roster-sha256 "$EXPECTED_ROSTER_SHA" \
  --official-path "$VERIFIED_INACTIVES" --official-sha256 "$EXPECTED_INACTIVES_SHA" > "$NEW_RESEARCH_SCENARIO"
```

The output is accepted by the existing SIM V7 `--personnel` native scenario adapter. It is not a separate input for downstream engines; those consume their standard frozen inputs. Do not overwrite any freeze or mark a game/engine accepted on the strength of a bridge result. The command does not fetch, run engines, deploy, or update state.

## Guarded Week 15 native plan

The existing pinned plan format additionally accepts `"stage":"postinactive_research"`.
Each game must include `"postinactive":{"official_path":"...","official_sha256":"...",
"roster_path":"...","roster_sha256":"..."}`. These pins are supplied independently
of the data files; an early weekly roster file can support identity but does not
replace the reviewed canonical roster or establish final game-day availability.
The actual UTC clock must be inside (T−95m, T−15m), and the requested runtime plus
two minutes must fit before kickoff. Both inputs are validated before dispatch
and revalidated by the game runner; no automatic collection is implied. The native
runner preserves the generated scenario as a separate output and checks all
official GSIS IDs and exact ledger fingerprint in the verified frozen SIM
configuration before Spatial/DOOE. The downstream receipt must match the same
frozen SIM SHA-256. Existing pregame plans do not opt in.
