# Prospective evaluation plan: Equations V / W / X, 2026 Weeks 13-16 (refs NFL-75)

Frozen before any Week 13 game. Nothing in this file, `CANDIDATES_FROZEN_WX.json`, `CANDIDATES_FROZEN_V.json`, `fit_choices.json`
or `engines/equations/{common,eq_w,eq_x,eq_v}.py` may change before Week 16 is scored. `prospective_wx.py score` refuses to
score if a model file hash differs from the freeze (code-drift check).

* W/X candidates: frozen 2026-12-02T12:16:22Z (7:16 AM ET). V: 2026-12-02T12:19:10Z (7:19 AM ET).
* Week 13 W/X predictions: `prospective/2026_wk13/predictions.parquet`, frozen 2026-12-02T12:33:17Z (7:33 AM ET), 671 rows,
  10 games, 56 rows with a stored book line. First Week 13 kickoff: KC@LA, Thu Dec 3, 8:15 PM ET.
  * An earlier freeze (12:24:48Z) used the stale pre-#186 KC@LA feed (`runs/board_feed_2026-12-03`: had Puka Nacua (IR),
    lacked Kenneth Walker III). It is kept in `prospective/2026_wk13/superseded_1224Z/` and will not be scored. The
    replacement uses a KC@LA sim_v7 feed regenerated with the current code (`feeds/kc_la_v2_2026-12-02/`). The models did not change.
* Weeks 14-16: run `prospective_wx.py freeze --week N --feeds <that week's committed feeds>` before that week's first kickoff.
  Weeks with no feed committed before kickoff are excluded and the exclusion is listed. Nothing is backfilled.

## Scoring (fixed)
* Lines: the stored book main line where it exists. Otherwise the proxy line = the engine's point-in-time median + 0.5, labelled PROXY.
* Thresholds: line+0/+10/+20/+30 (yards) and line+0/+1/+2 (receptions), line+0/+3 (carries).
* Metrics: Brier, log loss, CRPS (101-point quantile grid), reliability, and coverage above P80/P90/P95.
  CIs come from a paired game bootstrap: B=2000, seed 7, 90% interval.
* Players who do not record an offensive snap are unscored for every method alike. Seven frozen RB rows are flagged
  INA/DEV/RES on the Week 12 nflverse roster (`prospective/2026_wk13/roster_flags.csv`). They are kept, not edited, and are
  unscored if inactive.
* Decision rule (unchanged): a candidate beats sim_v7 mc only if the 90% CI of the log loss difference at line+0 AND line+20
  is entirely below 0 and CRPS is not significantly worse. Pooled over Weeks 13-16. Report-only. No default flips without Rico.
* V: Questionable/Doubtful availability log loss and returning-player snap-share CRPS, against status-only and pooled-ratio
  (B1) baselines, on players returning in Weeks 13-16. The injury files stop at 2026 week 10, so V prospective scoring is
  BLOCKED until a Week 13+ injury pull is committed. It fails closed and nothing is invented.
