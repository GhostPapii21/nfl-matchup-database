# NFL-60 / NFL-75 sprint checklist (kept in the repo: the Linear connector needs authorization in this session)

Status words: Implemented / Executed / Tested / Passed / Rejected / Blocked / Pending integration.

| # | priority | status | where |
|---|---|---|---|
| P1 | Tier-conditioned W (W1 NB r=42.1, W2 tier κ/ω + joint allocation, W3 efficiency law) | Implemented, Tested (24), Executed, **Rejected** (joint allocation alone Passed its ablation) | `engines/equations/eq_w3.py`, `research/eq_wx_tiers_r3_2026-12-02/RESULTS.md` |
| P1 | Tier-conditioned X (X1 τ², X2 tier carry allocation, X3 mixture k=80) | Implemented, Tested, Executed; passes vs mc, **Rejected** vs X_script | `engines/equations/eq_x3.py`, same RESULTS.md |
| P2 | Chronological ablation, fit 2025 / second-look 2024, B=2000 game-clustered | Executed; market lines unavailable pre-2026 wk8, proxy + fixed thresholds reported | `results_r3_indep.json`, `tables_r3.md` |
| P2 | Future-data corruption tests | Executed, **Passed** | `leakage_audit_r3.json` |
| P3 | Returning-player workload in all engines (one personnel JSON) | Implemented, Tested (5); consumed by sim_v7 mc/bias, spatial, DOOE. sim_v7 GR (drive replay) does not take shares: documented limit | `engines/sim_v7/opportunity.py::apply_workload`, `engines/spatial/workload.py` |
| P3 | Walker / Kyren / Corum / Rams WR scenarios | Executed (6 scenarios, no weights) | `research/thursday_kc_la_2026-12-03/` |
| P4 | Sunday QB blockers (BUF-NE, SF-NYG, PHI-ARI) | Covered by draft PR #191 (5 configs, executed by its author); GSIS IDs re-verified here; not rebuilt | `research/sprint_2026-12-02/PR_RECONCILIATION.md` |
| P5 | Reconcile #188-#200 | Executed (merge test + combined suite); nothing merged | `PR_RECONCILIATION.md` |
| P6 | Thursday KC@LA integrated run, 100k | Executed per scenario; re-run after final report / inactives | `research/thursday_kc_la_2026-12-03/` |
| P7 | CAR-TB missed upside | Executed; block-wide attribution done | `research/eq_wx_tiers_r3_2026-12-02/upside_diagnostic.json` |
| P8 | Sunday dashboards | see sprint README | |
| P9 | Combined regression suite | see sprint README | |
| P10 | Freeze passing candidates | nothing passed; round-1 freeze untouched | |

`projection_ready=false` everywhere. No production defaults changed (every new path is opt-in and a no-op without its flag or scenario file).
