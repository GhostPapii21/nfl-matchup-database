# Receiver layers — pre-registration (Rico t1237u, t1239u, t1240u)

Written and committed **before any grading** of these layers on the 2026 Weeks 6-12 sample (817 eligible FanDuel
receiving-yards rows, `tiered_rows.csv` on the box). The git commit timestamp of this file is the proof; the grading
commit comes after it. Research only: no live betting logic, weights, flags, `projection_ready`, protocol files,
REQUIRED_BOOKS, workflows, secrets or `pregame/*.py` are touched. Every number below is fixed now and will not be
tuned on the 817 rows. Priors come from football logic, not from the 817-row outcomes.

Reconciled with Blitz's parallel feasibility audit (`/workspace/rcv-layer/upgrades/scripts/audit_signals.py`,
counts only, no outcomes): signal definitions S1 (teammate out, prior target share >= 15%, Out/Doubtful) and S3
(snap jump, by gsis id via `roster_weekly_2026` pfr_id -> gsis_id) use Blitz's exact definitions; Blitz's QB-change
flag was postgame (current-week dropback leader), so S5 below replaces it with a pre-kick injury-report definition.
Blitz wrote no adjustment sizes; the sizes below are mine. This is the single pre-registration for both of us.

## Common rules

* Walk-forward: a row in week W uses only 2026 regular-season games with week < W and gameday < that game's date,
  plus completed 2023-25 seasons. NGS weekly rows only (never week = 0 season-total rows).
* Base projection for layers 1 and 2 = the frozen tiered median (`proj_tier`). Layer 3 starts from the FanDuel line.
* Call rule (layers 1, 2): projection - line >= +10 -> higher-alt (bet actual >= line+10); <= -10 -> lower-alt.
* Hit for a higher-alt call = actual >= line + 10. ROI per 1 unit at +140 / +160 / +180 = hit*odds/100 - (1-hit).
* Metrics: MAE, median AE, mean error; higher-alt n, hits, hit rate with Wilson 95% CI; ROI at the three prices;
  paired bootstrap (2,000 resamples, seed 20261205) CI on MAE difference vs the comparison projection.
* Missing data = unknown (row keeps the unadjusted projection and is counted as "not covered"), never zero.

## Layer 1 — coverage fit (route/target splits + separation vs expected coverage)

Receiver side (gsis id): 2023-25 splits from `history_route_coverage_2023_25.csv` (participation + pbp; targeted
routes only). Shrink each split's yards/target toward the player's all-coverage ypt with K = 30 pseudo-targets;
target share vs man/zone/one-high/two-high derived as n / (n / tgt_share), shrunk toward his pooled share with
K = 30 team targets. Covered only if the player has >= 30 charted 2023-25 targets.

Opponent side, two variants (this is the Sharp ablation, t1239u):
* **noSharp**: opponent defense's 2025 man share (man / (man+zone)) and one-high share (COVER_0/1/3 vs
  COVER_2/4/6/2_MAN) from `participation_2025` (prior season, always legal). League ref = 2025 league average.
* **Sharp**: the latest dated Sharp coverage-scheme snapshot whose "Updated" date is before the game date
  (man/(man+zone), MOFC/(MOFC+MOFO)); league ref = mean of the 32 teams in that snapshot. Weeks with no earlier
  snapshot = unknown (no backfill). Week 12 also gets the Nov 24 Sharp YPT-allowed-to-position factor:
  1 + 0.5*(team YPT to WR or TE / league mean - 1), capped 0.95-1.05.

Fit: ypt_factor = (m_opp*ypt_man + (1-m_opp)*ypt_zone) / (m_lg*ypt_man + (1-m_lg)*ypt_zone); tgt_factor the same with
target shares; same two factors for one-high/two-high. raw = product of the four; coverage factor =
1 + 0.5*(raw - 1), capped 0.90-1.10. L1 projection = proj_tier * coverage factor.

NGS ablation (t1240u): sep_z = (player's target-weighted avg_separation over 2026 NGS weekly rows with week < W, >= 10
targets) minus the position's league mean over the same rows, divided by 0.5 yd. Separation factor =
1 + 0.02 * sep_z * (m_opp - m_lg) / 0.10 (separation matters more vs man), capped 0.97-1.03; plus a man-neutral
term 1 + 0.01*sep_z capped 0.97-1.03. Graded L1 with vs without the NGS factor; missing NGS = unknown.

## Layer 2 — game script and pace

Team features from nflverse pbp, weeks < W: plays/game (pass + run plays), targets/game, neutral pass rate (downs 1-2,
wp 0.20-0.80, outside the last 2 minutes of each half), neutral seconds/play (time to the next snap in the same
drive, 0-60 s). Spread/total: FanDuel pregame snapshot with a pull time (Odds API strict-pregame cache Weeks 6-9;
repo `pregame/line_history` / `pregame/direct_lines` retrieved before kickoff for Weeks 10-12); otherwise unknown.
nflverse `games.csv` closing spread/total (no per-game pull time) is used only in a flagged sensitivity run.
Expected team targets: OLS fit for each W on 2026 team-games with week < W (each training game's features also
built from its own prior weeks): targets ~ prior targets/g + prior plays/g + prior neutral pass rate + prior
sec/play + team spread (points favored by) + total. Script factor = expected / prior targets/g, capped 0.80-1.20.
* L2-supp: proj_tier * script factor.
* L2-vol: expected team targets * player's prior target share (last <= 6 games) * prior yds/target shrunk toward
  the position's league prior ypt with K = 20 targets.

## Layer 3 — line-anchored blend (projection = FanDuel line + fixed adjustments)

| Signal | Exact rule (pre-kick knowable) | Adjustment |
|---|---|---|
| S1 teammate out | a WR/TE teammate with prior target share >= 15% (mean of last <= 6 prior games) and trailing offense snap share >= 50% is Out or Doubtful on this week's final injury report | +3.0 yds per such teammate, max +6.0 (rows whose own prior target share >= 10%) |
| S2 weather | outdoor game, pregame NWS packet retrieved before kickoff shows wind >= 15 mph at kickoff or precip chance >= 70% | -3.0 yds WR, -2.0 yds TE |
| S3 snap jump | prior-week offense snap % minus the mean of his snap % in weeks W-5..W-2 (>= 2 games) >= +0.15 | +3.0 yds |
| S4 role promotion | a same-position teammate with trailing snap share >= 60% is Out/Doubtful and this receiver's trailing snap share is 25-60% | +4.0 yds |
| S5 QB out | the team's dropback leader in its previous game is Out/Doubtful on this week's report | -4.0 yds |

Net adjustment capped at +/-8 yds. Higher-alt call when net >= +3 (bet actual >= line+10); lower-alt when net <= -3.
Rows with no signal keep the line. Timing flags: injury report timestamps are not in the nflverse file (final
report posts 1-2 days pre-kick; flagged); NWS packets exist only for Weeks 10-12 and only some were retrieved
pre-kick (others = unknown); games.csv observed wind (postgame fact) is used only in a flagged sensitivity.
Graded: MAE, median AE, higher-alt and lower-alt hit rates with Wilson CIs, ROI at +140/+160/+180, per-signal counts.
