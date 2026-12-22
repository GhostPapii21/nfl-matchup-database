# Native artifact archive transport

Prepare manifest schema `nfl-native-run-archive/1` with exact `run_id`, `native_receipt` and `files` list of `{"path": ..., "sha256": ...}`. Include the game-scoped native receipt and every successfully executed stage output exactly as referenced and hashed inside that receipt (plus its optional Ghost6 recall evidence if referenced). Receipts with a refused stage are preserved as refusals, not proof of successful native execution. Manifest must remain external to its own inventory.

```sh
NATIVE_ARCHIVE_ENABLE=1 python -m tools.archive_native_run --run-id "$RUN_ID" \
  --artifact-root "$NATIVE_OUT" --manifest archive-input.json \
  --manifest-sha256 "$APPROVED_MANIFEST_HASH"
```

Operators must check actual runner results and ensure only intended data enter the manifest. The command writes only to the pre-existing `data/native-run-archive` branch of this repository using the existing authorized `LEARNING_STATE_TOKEN`. If that branch is unavailable, transport refuses. Branch setup and Render opt-in are separate operations. The helper never force-pushes/rebases, retries an ambiguous push, or archives stdout. Same-run and concurrent writes fail closed. Limit: 24 payload files, 32 MiB aggregate, 64 KiB manifest, and a 60-second cap on each Git subprocess. If any Git push outcome is uncertain, read the archive branch for the specific immutable run path before retrying.

Use a disposable bare Git repository for tests; no hosted or production remote writes were executed during verification. A transport receipt is not a prediction, readiness statement, or provider run confirmation.
