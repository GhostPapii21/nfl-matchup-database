# Learning-cycle and mandatory recall boundaries (2026-12-10)

Audited integration parent a319037865e22987b11cfeb53bdd56f46d8b1b50.

| Surface | Verified implementation boundary |
|---|---|
| SIM V7 `python -m engines.sim_v7.cli run` | Requires generated pregame receipt before normal simulation. The direct Python simulator has optional enforcement and the deterministic diagnostic invokes it without enforcement. MC and GR are independent methods; bias is derived from MC. |
| Spatial `python -m engines.spatial.slate` | CLI validates a frozen pregame receipt. Direct `run_game` is not a CLI policy boundary. |
| DOOE `python -m engines.dooe.slate` | CLI validates frozen pregame receipt; direct `run_game` is not a CLI policy boundary. |
| `python -m pipeline.sim100k` | G0–G7 / Rocket, no mandatory learning recall guard. |
| `python -m snapshots.lock` | Review/Rocket and kickoff/price/PBP checks, no mandatory learning recall guard. |
| `dashboard.build`, `sunday.stack` | No universal mandatory-recall evidence. |
| GitHub Actions | Run 48081977061 on 26cb9350b succeeded, including learning-cycle step. This does not prove integration-branch execution or continued storage. |
| Render | December 9 12:02 UTC focused learning suite passed (44), learning cycle printed a receipt; 6 subsequent SIM V7 regressions failed, so cron exited 2. Not the same source revision as the integration candidate. |

The provider changes retain separate evidence, not automatic cross-provider recovery. GitHub archives the ledger and its byte-hash receipt for 30 days. Render may use an already provisioned mounted `LEARNING_STATE_DIR`; absent that, it logs byte hashes but the runner is ephemeral. No disk, secrets, deployment, merge or scheduled run is created by this patch. GitHub does not recover the Render writer state or vice versa. To prove same persisted history, use the same independently retained bytes in both providers, verify input/output hashes and restart/restore receipts. A changed publisher source remains refused and exits nonzero; do not remove the source pin to silence drift. Frozen forecasts and production weights remain untouched.
