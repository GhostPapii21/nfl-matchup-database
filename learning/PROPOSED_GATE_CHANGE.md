# Proposed gate changes — NOT APPLIED (needs Rico's OK), refs NFL-98
Evidence: QUARANTINE_DIAGNOSIS.md C1–C6.
1. **Render cron:** point `nfl-autonomous-learning-research` at main (or a fresh branch cut from main). Today it fails at exit 2 on a branch 214 commits behind.
2. **Persistence:** after the cycle, write the ledger and lessons store somewhere that survives (a Render disk, or commit to a dedicated `data/learning-ledger` branch with a scoped token). Both are infra/secret changes.
3. **Holdout gate (engines/learning_memory.py):** today `holdout_improved` must be strictly True. Option: allow shadow_eligible (never active/approved) when candidate holdout Brier ≤ baseline with holdout_n ≥ 30 across ≥ 3 weeks, pre-registered before the next run. 11 of the 51 quarantined lessons have candidate Brier below baseline (rule not re-tested; counts unknown under the new rule until pre-registered and run).
4. **Box fold:** move the /tmp/pgr fold to a durable path (e.g. /workspace/nfl-learning/pgr) and set PGR_DIR, so weekly_loop.py can run again.
5. **Slip lane:** adopt the NFL-106 generator rules (would move SGP pair lessons from quarantined to shadow_eligible for the slip builder only).
