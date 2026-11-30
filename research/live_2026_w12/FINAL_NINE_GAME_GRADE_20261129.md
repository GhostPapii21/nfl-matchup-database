# Week 12 Sunday nine-game official final audit (2026-11-29)

**Research-only. No claim of calibrated probabilities, bookmaker closing-line value, or production-ready grade.**
Created from ESPN official final status, play-by-play, and boxscore replay after games ended. Audited all six 1 PM and all three 4 PM NFL games: **9/9 final, 1,658 deduplicated play events**, each with stable ESPN play IDs, individual final boxscore, frozen pregame comparisons, and late-game directional evidence. Full contents are held in the recoverable Vercel sandbox snapshot `snap_Z1cZLHjtzyu8O2CuZ5X7iODZer7O` (source session `sbx_qzpcI9ESI1cdpuSrqydscv3ZW4rR`). **Snapshot expires Dec 29, 2026; it is not permanent GitHub archival.** The snapshot contains `nfl-matchup-database/research/live_2026_w12/2026_12_*/plays.jsonl`, `box.json`, `postgame_grade.json`, `event.json`, `directional_defense.json` (late only), and `research/live_2026_w12/directional/*.json`.

## Final game status and source coverage

| Start ET | Match | Final | Unique plays | Receiving-yards MAE* | Rushing-yards MAE* |
|---|---|---|---:|---:|---:|
|1 PM|NO at CIN|NO 9, CIN 19|182|21.15|16.42|
|1 PM|NYG at IND|NYG 34, IND 30|178|26.74|25.07|
|1 PM|NYJ at MIA|NYJ 23, MIA 12|190|17.07|15.54|
|1 PM|ATL at MIN|ATL 14, MIN 28|174|17.01|26.00|
|1 PM|TEN at JAX|TEN 20, JAX 37|179|16.44|13.03|
|1 PM|BAL at HOU|BAL 23, HOU 26 (OT)|202|22.71|15.96|
|4:05 PM|NE at LAC|NE 35, LAC 10|185|14.41|29.12|
|4:25 PM|SEA at SF|SEA 17, SF 20|190|22.22|9.50|
|4:25 PM|WAS at ARI|WAS 27, ARI 17|178|13.33|21.02|

*MAE is across **observed boxscore-matched player rows in the frozen November 28 dashboard opportunity board**; rows without verifiable matching boxscore player were excluded. **This is not the injury-adjusted three-model V7.3 output, and is not a clean out-of-sample calibration report.** Missing names are separately tagged `NOT_IN_BOXSCORE_ACTIVE_STATUS_UNVERIFIED`, not wrongly given zero. Players who appeared in a boxscore but were not really active for a market may also need manual review. Team transfers, IR, name normalization, and alternative-player role mapping still require full official inactives and participation verification.

## Player-by-player: what worked and what failed

### NO @ CIN
- **UNDERPROJECTED:** Chris Olave 129 receiving yards vs dashboard 63.0; Samaje Perine 64 rush vs 29.9; Jack Endries 45 receiving vs 13.0.
- **OVERPROJECTED / WRONG DISTRIBUTION:** Ja'Marr Chase 15 receiving vs 87.4, Mike Gesicki 11 receiving, 1 catch/2 targets. Don't elevate TE because team allows TE catches unless the actual TE earns first-read targets.
- **MISSING PLAYER:** Andrei Iosivas produced 51 receiving yards despite no individual projection in frozen board. Return-from-injury/participation feed gap.
- **ROSTER GATE:** Tee Higgins missing from boxscore should not be counted as a 0-yard prediction error; his inactive status must be checked before starting any game forecast.

### NYG @ IND
- **UNDERPROJECTED:** Malachi Fields 140 receiving vs 26.6; Jonathan Taylor 133 rushing vs 68.4 (two verified TD rushes of 30 and 32 yards); Anthony Gould 61 receiving vs 16.3; Tyler Warren 63 receiving vs 24; Taylor also 46 receiving vs 16.8.
- **MISSING HIGH-IMPACT PLAYER:** Xavier Gipson 49 rushing yards on a TD run, plus 67-yard punt-return TD; model lacked individual opportunity. Return-yard scoring must be kept separate from offensive yardage.
- **WRONG ROSTER:** Keenan Allen and Josh Downs were projected as Colts receivers in obsolete roster data despite no matching current boxscore; do not treat as legitimate 0-yard misses.
- **MECHANISM:** Passing to a secondary receiver with vertical routes and multiple long gains; multiple successful perimeter rushes, not merely Taylor volume.

### NYJ @ MIA
- **UNDERPROJECTED:** Ollie Gordon II 48 receiving vs 11.5; Mason Taylor 50 receiving vs 20.5; Garrett Wilson 94 receiving vs 67.9; Adonai Mitchell 65 receiving vs 43.0.
- **OVERPROJECTED:** Breece Hall 23 rushing vs 52.0; highlights role/rush matchup danger.
- **CORRECT DIRECTION:** Garrett Wilson remained a receiving focal point but upper ceiling and secondary mismatch were understated.

### ATL @ MIN
- **UNDERPROJECTED:** Bijan Robinson 151 rush on 27 carries vs 87.7; Drake London 108 receiving vs 83.4; T.J. Hockenson 73 receiving vs 39.0. Justin Jefferson was a highly targeted player (13 targets, 8 receptions, 74 yards).
- **MECHANISM:** Bijan run volume plus explosive gains; Hockenson middle-of-field TE opportunity. WR/TE first-read redistribution important.

### TEN @ JAX
- **UNDERPROJECTED:** Carnell Tate 141 receiving on 8/9 vs 49.8; Brenton Strange 58 on 5/5 vs 31.4; Josh Cameron 58 on 5/6 vs 37.5. Tate hit vertical/explosive plays.
- **GOAL-LINE BLIND SPOT:** Chris Rodriguez Jr. 38 rushing yards on 12 carries, but **three 1-yard rushing TDs**, all verified in official scoring PBP. A modest rushing-yard projection does not mean low TD potential; goal-line personnel counts matter.
- **ROSTER ERROR:** Wan'Dale Robinson in historical projection without matching current roster/boxscore must be excluded.

### BAL @ HOU (OT)
- **UNDERPROJECTED:** Zay Flowers 110 receiving vs 61.9 with verified 75-yard TD catch; Derrick Henry 83 rushing on 20 carries vs 56.8; Nico Collins 102 receiving vs 70.7; Justice Hill 41 rush on 8 carries plus a verified 3-yard rushing TD.
- **MISSING PLAYERS:** Devontez Walker 57 receiving yards; Matt Hibner 37, Marlin Klein 29. Need newly activated/depth receiver discovery, first-read/route hierarchy and big play tail.
- **MECHANISM:** Flowers vertical tail while Henry's carry floor and Hill's distinct rushing/goal-line role were underweighted. Henry's real rush yardage was 83, not the previously mentioned preliminary 86.

### NE @ LAC
- **CORRECT MATCHUP:** Omarion Hampton **exactly 100 rushing yards**, 22 carries vs 71.3 projected; 4-yard rushing TD. A 100-yard threshold is a win if that exact wager was placed.
- **LARGEST MISS:** Rhamondre Stevenson **109 rushing yards** on 18 carries vs 44.8, with **three rushing TDs and one receiving TD**; his 31 receiving yards also support a true multipurpose opportunity. Opponent allowed RB rushing efficiency and goal-line concentration.
- **UNDERPROJECTED:** Eli Raridon 69 receiving vs 29.9. Position-based TE allowance should be distributed by actual participation and packages.
- **OVERPROJECTED / ROTATION:** DeMario Douglas 18 receiving vs 48; Efton Chism and TreVeyon Henderson not matched to boxscore, not assumed zero.

### SEA @ SF
- **WINS:** Jaxon Smith-Njigba **138 receiving yards** (7 receptions/8 targets) vs 89.9, clears 100+; Mike Evans **39 receiving yards** (2 catches/8 targets) clears user 30+ requirement. Christian McCaffrey caught a verified TD in Q4.
- **EXACT SLIP LOSS:** George Kittle **2 receptions** on 8 targets for 55 yards and 1 TD. User required 3+ catches. The opportunity count was present, conversion rate 25%; do not call this a volume omission.
- **OVERSIGHT:** Deebo Samuel Sr. **87 receiving yards**, six catches on eight targets vs 21.2 yard, 3.4-target original baseline. His 0.5-yard pregame aDOT indicates screen/YAC role, but 4-game sparse sample / backup QB usage wasn't modeled as a potential route profile transition.
- **OTHER:** Emanuel Wilson did not play (inactive); pregame 61.1 rushing yards should be excluded, not a legitimate miss. Seattle surrendered 9 sacks according to play descriptions; defensive sack direction/individual blocker loss UNKNOWN without charted pressure arrival, even though sacks are verified.

### WAS @ ARI
- **WINS:** Trey McBride **6 receptions** on 9 targets for 67 yards, clears six-catch user threshold; Treylon Burks **18 receiving yards** on one catch/two targets, clears 10+; Stefon Diggs 66 receiving vs 48.7.
- **UNDERPROJECTED:** Tyler Allgeier 83 rushing vs 50.4; Simi Fehoko 49 receiving vs 15.7; Bam Knight 54 rush vs 30.0.
- **MISSING ROSTER / OPPORTUNITY:** Michael Wilson and Terry McLaurin not matched to boxscore; active status not established. Do not count a missing row as verified 0 or a valid yardage loss.
- **GAME SCRIPT:** Josh Johnson's interceptions and erratic passing made McBride's catches hard-won; players like Burks had too little volume for robust pregame confidence.

## Exact slip grading versus model error
Based on explicit user-reported thresholds, distinct from unverified sportsbook ticket:
- **Hit:** Mike Evans >=30 receiving (39), JSN >=100 receiving (138), Omarion Hampton >=100 rushing (100 exactly), Trey McBride >=6 receptions (6), Treylon Burks >=10 receiving (18).
- **Miss:** George Kittle >=3 receptions (2). The user also mentioned Christian McCaffrey anytime TD; a fourth-quarter receiving TD is in official play-by-play.
- **Not reconstructed:** full priced ticket, all legs, parlay odds, placement time, book source and settlement status. Cannot assert ticket ROI, true CLV, or full parlay outcome without an exact frozen ticket.

## Technical audit / remediation
- Official final statuses `9/9`, full play streams `1658` events, source `ESPN summary/drives`; no guarantee every provider's play detail has coverage/rusher blocked metrics.
- New `scripts/live_week12_early_monitor.py` grades every final game and writes full plays, boxes and directional late summaries. Fixed previously faulty `norm_person` accent normalization and missing-boxscore as zero errors (commit `e867a9becb1808dd6e4deb31d228235983f0e464`). Preserve report's precise baseline; do not call this a V7.3 calibrated model success.
- Primary live monitor Render cron ended at 17:55 ET; manual replay and expiring Vercel snapshot recover finals. **Permanent full-play-by-play archival still blocked**, despite this permanent textual GitHub audit. Recover from snapshot before Dec 29.
- Priority fixes: (1) Official active/current roster + teammate opportunity allocation; (2) goal-line usage within 2/5/10; (3) WR route-specific first read and QB/WR compatibility with screen/YAC and deep tails; (4) run volume vs defense front direction, explosive run probability; (5) QB throw side separated from rush-origin side; (6) game-script-dependent possession/usage; (7) cross-validated pregame probability and thresholds, not postgame averages.
- Never count a prior final game as a prospective forecast; replay on dates held out from any fitting.
