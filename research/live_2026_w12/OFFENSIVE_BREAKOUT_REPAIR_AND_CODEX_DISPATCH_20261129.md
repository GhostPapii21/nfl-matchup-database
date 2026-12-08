# 2026-11-29 offensive breakout readout and Codex defensive handoff

**Owner request:** delegate all 9-game defensive sack/interception/tackle/OL-side investigation to Codex; independently tighten offensive role/defensive matchup ceiling discovery. No merge or `projection_ready=true` from these results. All final results are retrospective **illustrations**, not forward-trained calibration.

## Codex dispatch status
- Complete separate defensive agent implementation brief: [GitHub #173](https://github.com/GhostPapii21/nfl-matchup-database/issues/173). Includes nine event IDs, full official PBP, evidence-only rush side/blocker attribution, Colts last five sacks, multi-sack defenders, QB mobility, roster tests, isolated PR, and ban on GitHub Actions.
- A GitHub add-assignees request for the literal username `codex` returned no agent assignment on readback. A Linear delegate `Codex` attempt returned `Could not find user "Codex" for delegate`. **No Codex execution, agent session, or PR verified.** Owner must enable/assign Codex via the GitHub issue's Assignees agent picker (or via Codex Cloud after connecting repo). Do not falsely mark delegated execution as started.
- Previous defensive baseline module: `tools/five_game_pass_protection_audit.py`, `tools/defender_prop_opportunity.py`. The independent Codex PR should not overwrite current offensive code.

## Offensive-side changes actually coded and executed
- `tools/offensive_role_ceiling_research.py` is a sidecar before `SIM V7.3`: screens separate target-volume, vertical-explosive, screen/YAC, and rushing-volume groups; tracks pregame 5-game carries/targets, role-based what-if high envelope, season QB sample size, opponent WR/TE/RB yards allowance, pass/rush explosives, and opponent combined blitz/sack suppression risk. **Does not inflate simulation means or output betting probabilities.**
- Merges weekly player history shards and deduplicates multiple projection rows, retaining the most recent pregame baseline. Fixed especially split Bijan Robinson role logs: previous version misread late weeks as only two games.
- Week-specific cutoff for new/future boards; no post-kickoff information used as a pregame feature. A 13th-week board can use week 12 once its data is available.
- Targeted watchlists expose **Deebo Samuel** (screen/YAC) despite 3.4 baseline targets and ~21-yard mean; **Carnell Tate**, **Malachi Fields** in vertical-explosive group even when baseline 50 and 27 yards; **Zay Flowers** target-volume and broader upside; **Bijan Robinson** rush-volume lane.
- **Chase defense red-team:** pregame New Orleans defense in frozen board blitzed ~39.7% with ~8.5% sack rate; the watchlist now warns a high-blitz/high-sack opponent can impair reception conversion. Chase went 1 catch/5 official targets for 15 yards, plus defensive pass interference on an incomplete no-play. Do not assert the exact defensive coverage or QB error without charted film/target quality. This flag is a research warning, not a validated 15-yard projection.
- Need further roster verification: `official_inactives` absent in frozen boards; historical names such as Emmanuel Wilson, Tee Higgins, Keenan Allen can contaminate top candidates. Every player is `NOT_READY` until game-day active QB/route/lineup confirmation.
- One role pattern still **not explained** by the new high envelope: Deebo 87 final vs ~37-yard what-if; Carnell Tate 141 vs ~70; Fields 140 vs ~62; Bijan 151 vs ~88; Stevenson 109 vs ~48. That means short-list discovery **improved**, but distribution-tail accuracy remains a substantial **unfixed gap**. Do NOT claim the new model would have forecast these actual yardage figures.
- `tools/run_sunday_v72_scheduled.sh` invokes the new sidecar and its test suite before isolated V7.3 research simulation. This is the Nov 29 one-date script; **no next-week production cron deployment or completed three-engine recalibration verified**.

## Minnesota run defense: quality-of-opponent / workload hypothesis
Verified ESPN box scores for Minnesota's ten most recent games through Nov 29:
- Detroit Nov 1: Jahmyr Gibbs 23 carries, **153 rush yards**.
- Buffalo Nov 10: James Cook III 31 carries, **107 rush yards**.
- Atlanta Nov 29: Bijan Robinson 27 carries, **151 rush yards**.
- Indianapolis Oct 25: Jonathan Taylor 18 carries, **95 rush yards**.
- Miami Oct 4: Ollie Gordon II 9 carries, **100 rush yards** (explosive outlier).
- San Francisco Nov 22: Christian McCaffrey 12 carries, 49 yards.
- Tampa Bay Sep 27: Bucky Irving 15 carries, 46 yards.
Other opponents: Chicago Swift 16/45, New Orleans Miller 10/30, Green Bay Kaleb Johnson 10/42.
In these ten matchups, four featured backs had at least 18 rushing attempts: 3 reached 100+, the fourth reached 95. Of the other six featured backs, only Gordon reached 100+. **Small selected descriptive sample**, not proof of a structural soft spot: need run-lane defense, line vs front and RB archetype adjustment, opponent quality and opportunity normalized by plays.

## Exploratory historical walk-forward, revised deduplicated sample
- 1,243 player-game rows from players appearing in Week 12 boards; prior 3 tracked games as strictly prior features for evaluation weeks 6-11; no current-game feature leakage, but survivorship/selection bias and missing full role histories remain. No market odds or opponent chart.
- Receiver 80+ test: 883 observations. Flag prior 3 games >=7 average targets: 42 TP, 113 FP, 47 FN, 681 TN; precision 27.1%, recall 47.2%. Pure prior 3-game >=80-yard mean: 21 TP, 37 FP, 68 FN, 757 TN; precision 36.2%, recall 23.6%.
- RB 100+ test: 360 observations. Flag prior 3 games >=16 average carries: 19 TP, 44 FP, 12 FN, 285 TN; precision 30.2%, recall 61.3%. Prior 3-game >=100-yard mean: 3 TP, 14 FP, 28 FN, 315 TN; precision 17.6%, recall 9.7%.
- **Conclusion:** opportunity detects more future breakouts, especially rushers, but has many false positives; cannot turn flags into bets. Receiver yardage baseline was more precise than target-volume heuristic. Need out-of-time holdout with conditional zone/man, CB and LB inactives, line injury, QB-specific first reads and matchup coverage; fit tail mixture rather than move means upward automatically.

## Test receipts
- `python -m unittest -q tools.tests.test_offensive_role_ceiling_research tools.tests.test_offensive_walkforward_window tools.tests.test_defensive_backtest tools.tests.test_pregame_directional_defense`: **13 tests passed** in Vercel sandbox.
- `python -m tools.offensive_role_ceiling_research --slate 2026-11-29 --out /tmp/offense_final_screen.json`: 10 saved boards, 205 unique player-role rows after deduplication.
- `python -m tools.walkforward_breakout_research --cutoff-week 12 --out /tmp/revised_breakout2.json`: 1,243 historical examples, every scoring row has features_max_week strictly less than evaluated week.

## Required next acceptance before forecasting
1. Verified current roster/inactive/starting QB from official inactives and snap/route feed, including reactivated WRs and replacements. This is a **blocking gate**, not optional caution.
2. Per-player explosive event odds by route depth/coverage and receiving YAC; rush designed-vs-QB scramble vs goal-line touches; distinguish P80/P90 from illustrative `hypothetical_high_yards`.
3. Target/catch conversion conditional on QB pressure/coverage/defender vs clean pocket, first-read and pass-block injury, not opponent WR yards per game alone.
4. Defenses and coaching: confirm Minnesota run-lane pattern against 18+ carry lead backs versus comparable schedule; separate Saints vs Bengals player route and defensive coverage to avoid overfitting single-day outcome.
5. Fit and freeze forecast before a new week's kickoff; validate against untouched later games; show precision/recall, interval coverage, negative-control games, active/role failures, and offered odds/EV before changing `projection_ready` or recommending aggressive alt thresholds.
