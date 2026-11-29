# Opportunity fixes: backs, stars, route participation, QB vs pressure/blitz (Nov 29, 2026)

Four fixes were tested on top of the usage simulation, using only pregame information. Each stage is a logistic layer
on the simulation's own chance. It was fitted on 2024-25 and scored on 2026 weeks 5-12, which the fit never saw. It
was then checked again on the weeks 10-12 boards exactly as they stood before kickoff
(`research/opportunity_live_track_2026-11-29`). A change is kept only if it lowers both Brier and log loss and its
new terms have |z| >= 2.

```bash
python3 -m dashboard.backtest_opportunity --seasons 2024 2025 2026    # rows (needs nflverse pbp, rosters, snaps, FTN 2023-26 in pregame/.cache)
python3 research/opportunity_fixes_2026-11-29/study.py                 # stages S0-S3 -> results.json
python3 research/opportunity_fixes_2026-11-29/live_check.py <dir>      # weeks 10-12 boards -> live_check_results.json
```

## What each fix did

| Fix | 2026 backtest (1,292 receiver / 374 back games) | Weeks 10-12 boards (383 / 120) | Kept? |
| --- | --- | --- | --- |
| Recalibrate + "stop shrinking stars" (projected volume term) | Mixed: receiving 100+ and backs' 70-90+ got worse on Brier. Volume term z 1.5 (receivers), 0.7 (backs) | Not run alone | No |
| Snap share (route-rate proxy): snap share over 8 games, last 3 minus that, targets per snap | Better on Brier and log loss at every line, receivers and backs. Snap share z 2.3-5.0 (receivers), 2.0-3.3 (backs) | Receivers better at every line. Backs worse (80+ Brier 0.118 -> 0.124) | **Receivers yes; backs no** |
| True route participation (on the field for dropbacks, targets per route) | nflverse has not posted 2026. On 2024 -> 2025: a small extra gain for receivers (80+ Brier 0.06726 -> 0.06713, z 2.0), none for backs | n/a | Not usable live yet |
| QB vs blitz and pressure (defense blitz/pressure rate x the offense's yards per dropback against each minus without) | Worse than snap share alone for receivers at every line; mixed for backs. Every term |z| < 1.2 | Not run | No |

Once snap share is in, the volume term drops to about zero. The "stars come in low" problem was mostly players who are
on the field more than their target or carry share says.

## Receivers, before and after

| Line | 2026 backtest Brier, sim -> fixed | Weeks 10-12 Brier, sim -> fixed | Weeks 10-12 said / hit |
| --- | --- | --- | --- |
| 70+ | 0.09352 -> 0.09345 | 0.1000 -> 0.0996 | 12.1% -> 13.0% / 13.8% |
| 80+ | 0.07558 -> 0.07553 | 0.0746 -> 0.0742 | 9.0% -> 9.7% / 9.4% |
| 90+ | 0.05536 -> 0.05510 | 0.0568 -> 0.0559 | 6.6% -> 7.1% / 7.0% |
| 100+ | 0.03727 -> 0.03720 | 0.0358 -> 0.0354 | 4.9% -> 4.7% / 4.4% |

Against FanDuel's alt rungs (weeks 11-12):
- **80+ (116 rungs):** FanDuel 0.1032, sim 0.1047, fixed 0.1044. A half-and-half blend with FanDuel stays at 0.1021.
- **100+ (75 rungs):** FanDuel 0.0955, sim 0.0943, fixed 0.0933. The blend improves from 0.0933 to 0.0926.

## Backs

Backs run low every season: at 80+ the simulation said 15.4% / 15.3% / 15.2% in 2024 / 2025 / 2026, and 16.8% / 17.2%
/ 18.4% hit. Raising them helps the 2026 backtest but not the weeks 10-12 boards, because the misses are mostly in
which backs get there, not how many. FanDuel's price beat every version of our backs' number on weeks 11-12 (80+ Brier
0.155 vs 0.184-0.191). So the board keeps the simulation for backs and leans on the book. A carry-share term was also
tested (z 0.05-0.95) and did not help.

## In the board

`dashboard/opportunity_recal.py` with `dashboard/opportunity_recal.json` (weights fitted on 2024-2026). `dashboard/build.py`
applies it to pass catchers after the simulation. The simulation's own table stays as `yards_sim`, and the recalibrated
one replaces `yards`, so the Opportunity tab and the best-bet finder both use it. Research only.
