# Ghost6 autonomous intelligence directive (research only)

Source inspected: https://appliedaihub.org/blog/the-10-line-prompt-autonomous-ai-agent/ (May 27, 2026).
The article specifies agent identity, a mission and goal, task decomposition, per-task rationale, dependencies, execution, evaluation, automatic strategy revision and continuation until completion. It additionally recommends limiting revisions to two per task and warns that narrated execution is not actual execution.

Ghost6 adaptation: recall point-in-time lessons before research; plan evidence tasks; use authoritative sources; compare competing explanations; challenge findings; execute existing engines through protected entrypoints; verify artifacts independently; grade outcomes; quarantine unvalidated learning; stop on acceptance, deadline or blocker. No autonomous production changes or wagering.

## Audit at 9d5cd218a74211c9b69931ca003f1d15084f613b

Existing MASTER_PROMPT.md supplies analyst instructions. ghost6/jobs.py supplies durable job events, leases, retries and dependency scheduling. ghost6/__main__.py exposes recall, ingest, health and reconcile. Reuse these rather than create another queue. Open PRs 313/314 cover overlapping receiver research; neither is merged here.

## Adapter status

autonomous_mission.py validates explicit task graphs and enqueues through JobQueue; evidence evaluation and bounded refinement are helper functions. It does not generate tasks from natural language, register handlers, persist refinement counters, enforce evidence acceptance on downstream dependencies or run a recursive mission automatically. Existing queue deadlines are not hard execution timeouts. Do not wire this into production until these gaps are resolved.

Next integration: register allowlisted research handlers; enforce recall and evidence validation before job success; persist refinement and budget state; generate dependency-safe follow-up tasks; verify independent evidence and simulation receipts; test crash recovery and deadline handling; demonstrate autonomous discovery on a blinded matchup; verify Render and GitHub runs. Existing readiness remains unchanged. No model weights changed.
