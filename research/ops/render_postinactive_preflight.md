# Render preflight (research-only; no dispatch)

The existing daily learning cron does not execute a native forecast. It passes an empty scratch simulation directory to the output auditor. The separate 15-minute prop cron uses a kickoff window only, and fetches FanDuel only; **its successful exit is not proof of official inactive publication or a native run**. A scheduled 13:00 UTC December 20 tick returned `PROP_CAPTURE=NOT_DUE`.

Render's cron trigger only re-runs each service's fixed deployed command, not arbitrary commands; no existing verified deployed service accepts a current-slate one-game native smoke. Do not repoint a legacy replay service or print/read stored credentials. The safe path is to verify an exact approved dispatcher revision and entry point before any deploy, or execute and verify the distinct local native runner.

Prior to a one-game smoke, separately verify the official kickoff and official NFL final inactive page. Produce a local JSON attestation with schema `nfl-official-inactives-attestation/1`, `game_id`, timezone-qualified `kickoff_utc`, `published_at`, `retrieved_at`, `status: "official_final"`, official NFL `source` URL, and `club_inactives` mapping both team codes to lists. Empty lists are allowed only when explicitly verified. Obtain its expected SHA-256 from an independent approved evidence step; never accept a caller-generated hash as provenance.

```sh
python -m tools.postinactive_preflight --game-id "$GAME_ID" --kickoff "$VERIFIED_KICKOFF" \
  --evidence "$APPROVED_ATTESTATION" --sha256 "$PINNED_ATTESTATION_SHA256" --runtime-seconds 900
```

The command uses current time, never writes, and permits 1 game, a 900-second ceiling, and a separate two-minute reserve. A human or independently verified scheduler must still enforce the timeout when executing the separately owned native runner. No player evidence is read from box scores, no fees are incurred, and no service or production settings change. Valid locally pinned input and a pass do not constitute authentication of the evidence source, official post-inactive ingestion, native completion, or production readiness.
