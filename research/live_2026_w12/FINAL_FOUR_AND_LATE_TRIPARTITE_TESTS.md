# November 29, 2026 Week 12: final-game baseline audits and late-window tripartite tests

**Research only. Not production-ready.** Frozen baseline data is `dashboard/data/2026_12_*.json` (retrieved sportsbook quotes November 28 at 15:01:01Z, not kickoff closing odds); some original boards have known inactive/traded player errors. Corrected SIM V7.3 research replay is a separate, uncalibrated artifact.

## Four official finals as of initial audit
|Game|Receiving MAE (yd)|Rushing MAE (yd)|Main failures|
|---|---:|---:|---|
|NO@CIN|22.07|20.17|Chase 15 actual vs 87.4 old baseline; Olave 129 vs 63; Higgins OUT improperly still counted in original grade|
|NYG@IND|25.53|23.68|Fields 140 vs 26.6 old baseline; Jonathan Taylor 133 rush vs 68.4; stale traded Colts player Keenan Allen and others invalidate unfiltered MAE|
|ATL@MIN|15.68|26.97|Bijan 151 rush vs 87.7 old baseline, Hockenson 73 rec vs 39|
|TEN@JAX|16.8|12.85|Carnell Tate 141 rec vs 49.8; Strange 58 vs 31.4; Cameron 58 vs 37.5; Rodriguez three verified one-yard rushing touchdowns, despite 38 rush yards|

**Status:** NYJ@MIA and BAL@HOU were not final at the freeze of these grades; do not grade before official post state.
**MAE caveat:** The original dashboard projection was *not* the separately updated 100k-method injury-adjusted research rerun. Raw MAE includes inactive players and does NOT measure clean predictive quality.

## Afternoon test results on frozen pregames
New executable code: `tools/week12_tripartite_audit.py`
Executed successfully with **6/6 structural/data checks passed**, status `PASS_RESEARCH_TESTS_GOAL_LINE_UNCERTIFIED`. Scores are heuristic priorities, not prop win probabilities; neither calibrated nor retrospectively backtested. Only selected obvious official inactive names have been filtered; full roster gate remains incomplete.

- SEA @ SF opportunity: Jaxon Smith-Njigba 100, McCaffrey 77.1, George Kittle 66.4, Mike Evans 57.1; explosive: JSN 100, Evans 100, Rashid Shaheed 66.9; goal-line **red-zone proxy only**: McCaffrey 100, Charbonnet 47.5.
- NE @ LAC opportunity: Omarion Hampton 86.4, Stevenson 67.4, DeMario Douglas 55.1, Mack Hollins 47.8; explosive: Quentin Johnston 93.1, Tre Harris 91.8, Kyle Williams 91.8 (role-volume caution), Hollins 89.7; goal-line **red-zone proxy only**: Hampton 100, Stevenson 90.
- WAS @ ARI opportunity: Trey McBride 96.7, Michael Wilson 75.4, Stefon Diggs 63.6, Antonio Williams 55.7, Chig Okonkwo 54.5; explosive: Michael Wilson 86.1, Terry McLaurin 87.9, Treylon Burks 87.2 (role caution); goal-line **red-zone proxy only**: Jeremiyah Love 86.5, Jacory Croskey-Merritt 83.1, Tyler Allgeier 80.6 (role/active check needed).

## Measurable pregame repeatability observations
- Jaxon Smith-Njigba last-five tracked targets: 16, 12, 11, 10, 10, with 16 explosive gains in 8 tracked games; true stable opportunity volume.
- Mike Evans last-five tracked targets: 6, 8, 10, 5, 7 with 10 explosive gains in 5 games, but Mac Jones, wind, Seattle defense and recent injury limit certainty.
- McBride last-five tracked targets: 13, 8, 8, 5, 14; Washington allowed ~10.25 TE targets and 85.5 TE yards/game, with Josh Johnson QB uncertainty.
- Michael Wilson last-five tracked targets: 7, 7, 8, 15, 7; aDOT 11.44, 6 explosive gains. Strong volume plus deep-capability candidate.
- Antonio Williams last-five tracked targets: 4,7,6,2,11; recent opportunity spike has not yet established stable first-read share.
- Hampton last-five rushing attempts: 7,9,13,22,14; 19 red-zone rushes in 8 tracked games, but individual inside-5 and inside-2 splits absent.
- Stevenson last-five carries: 14,6,19,6,6; substantial committee variability. 12 red-zone rushes in 8 games, no verified inside-5 personnel.
- Zach Charbonnet last-three tracked rush attempts: 6,16,20; Emanuel Wilson inactive, so extra work possible but unproven and SF run defense strong.
- Chig Okonkwo last-five tracked targets: 7,4,7,8,5; Arizona allows ~5.6 TE catches/game and 8 receiving TD to TE in 8 sampled games; red-zone passing share not proven.

## Required next changes
1. Do not relabel a red-zone proxy as an actual inside-the-five touchdown projection. Ingest play-level goal-to-go carry/route and substitution records.
2. Require player roster active on game day and actual first-read/route share before selecting low-volume high-explosive candidates.
3. Train and score upper-tail probabilities on **frozen prior weeks only**; no results used as forecasts for their own date.
4. Separate actual role/carry/target error from yards-per-target/attempt error; treat TD count separately from rushing yards.
5. Replay all final games with graded, frozen, injury-clean projections and archived point-in-time bookmaker quotes (not fabricated closes).
6. Capture late games alongside early games using `scripts/live_week12_early_monitor.py`, now covering nine total games, with 4:25 games legitimately NOT_STARTED until kickoff; baseline final grades are post-only.
