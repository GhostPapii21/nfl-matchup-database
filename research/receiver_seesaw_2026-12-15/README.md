# Evans / Samuel receiving seesaw, and what it means for SF @ LAC (Week 15)

Research only. `projection_ready = false`. Nothing here changes a production weight.
Built 2026-12-15 for Rico's Ghost6 research mission. Game: **SF @ LAC, Thu 2026-12-17 8:15 PM ET**
(kickoff 2026-12-18T01:15Z per the NFL.com week-15 capture `data/schedule/nfl_official_schedule_2026_15.json`). SF is a
4-day turnaround from the Sunday win over the Rams. Market at build time: SF -10.5/-11.5, total 49.5.

## Answer

**The seesaw is a combination, and the matchup part is the weakest piece of it.** In order of evidence:

1. **Two different kinds of volume.** Samuel's targets are play-called: 18 of his 43 targets are FTN "designed" throws
   (screens and set plays), only 13 are first reads, and he adds 1-5 designed runs a game. Evans' targets are read-based:
   53 of 63 are first reads, none designed. Designed volume is chosen before the snap; read volume depends on the
   coverage and the QB. That is why the two move independently.
2. **Conversion variance, not allocation, in Seattle.** Equal 8/8 targets. Evans got 8 first-read targets from **Mac Jones**
   (Purdy out, ankle), only 4 were catchable, 39 yds (53 below what his targets usually produce). Samuel's 87 came almost
   entirely after the catch (88 YAC). Seattle came in allowing 7.2 YPT on deep balls vs a 12.7 league rate.
3. **Explosive-play variance.** League-wide, the yardage leader of a WR pair flips in **43.8%** of consecutive games when their
   prior shares are within 10 points (n=436). Samuel's 80 vs the Rams includes a 52-yd catch (65% of his yards).
4. **Personnel.** Keenan Allen got 7 targets in both games where Evans (wk10) or Samuel (wk13) was out, and 3-4 when both
   played. League-wide, a newly vacated share is the only mechanism that improved held-out prediction (small effect).
5. **Matchup (defensive alignment / route vulnerability): not supported.** The measurable proxy (depth x side of targets
   allowed, opponent-adjusted) did not predict which WR of a pair gets the ball or the yards, in 2024-25 or held-out 2026.
   It also got Minnesota backwards. True alignment and route data for 2026 does not exist in any free source, so the
   alignment version of the hypothesis cannot be tested at all.
6. **Injury.** League-wide, a receiver returning after 2+ missed games averages 8 yds under his baseline. Evans and Samuel
   did not show it: Evans had 109 in his return (wk11) on 43% of snaps, Samuel 8 targets in his (wk14) on 45%.

**Strongest repeatable pathway vs LAC:** on usage plus the one LAC weakness that held in every window, **George Kittle**
(LAC allows 9.4 YPT to TEs, 10.0 over the last 5, league 7.1; Kittle is Purdy's top first-read target). That is a
descriptive read, not a validated edge: the matchup layer failed held-out. **Between Evans and Samuel the evidence is not
enough to pick one**, and with both carrying injuries on a 4-day week, Thursday's inactives matter more than any matchup.

**Update after the zone method (see "Zone method").** By throw zone, LAC leaks deep (3rd most deep-vulnerable,
deep middle and deep right worst) and is solid short middle. Evans is the only SF receiver with a real deep mix (35%),
so he is the best zone fit, ahead of Kittle. The vertical-threat effect is in the right direction in both test windows
(+1.5 yds dev, +5.9 held-out) but not significant, and zone-match picks are a coin flip league-wide. So: Evans is the
lean on the zone read, weight 0, and the pick still depends on Thursday's inactives.

## Phase 1: games verified

All box scores reconcile: 44/44 receiver rows vs official gamebooks and 37/37 vs Rico's five ESPN screenshots
(`out/reconciliation.json`). QB per game from nflverse pass attempts; injuries from nflverse reports (wk1-13) plus
NBC Sports/RotoWire (12-14).

| Wk | Game | Score | SF QB | Evans | Samuel | Allen |
|---|---|---|---|---|---|---|
| 6 | WAS @ SF (Mon 10/19) | SF 23-17 | Purdy | 40% snaps, left in Q3 (Achilles) | OUT (hamstring) | not yet on SF |
| 10 | SF @ DAL | SF 46-40 | Purdy | OUT (Achilles) | 68% | 48% |
| 11 | MIN @ SF | SF 35-10 | Purdy (Jones 1 att) | 43% (first game back, 34 days) | 52% | 57% |
| 12 | SEA @ SF | SF 20-17 | **Mac Jones** (Purdy ankle) | 67% | 66%, shoulder injury Q4 | 53% |
| 13 | SF @ NYG | SF 33-23 | Purdy | 66% | OUT (shoulder) | 63% |
| 14 | LA @ SF | SF 27-12 | Purdy | 68% | 45% (back after 14 days) | 50% |

Week 6 was not a shared game (Samuel out). Shared Evans+Samuel games: **11, 12, 14 only**. Week 12 is also a QB-change game.

Full per-receiver ledger (snaps, est. routes, targets, share, first-read targets and share, TPRR est., rec, yds, yds share,
air yards and share, aDOT, YAC, YPRR est., YPT, catchable %, contested, drops, long, yds ex-long, first downs, 3rd-down and
red-zone targets, targets by quarter and score state, screen/motion/play-action/blitz targets, designed/2nd-read/checkdown
targets, throw depth and side): `out/ledger_sf_receivers_wk6_10_14.csv`.

**Routes are estimates** (snap share x team dropbacks). nflverse has no 2026 route participation.

## Phase 2: alignment and routes: not available

No free 2026 source has per-play alignment (outside/slot/inline/backfield/motion/bunch), routes run by untargeted players,
route type, or coverage assignment. nflverse `pbp_participation_2026` is 404; the sim's own audit says
`measured_alignment_by_receiver_available=false`. Per the brief, nothing is inferred from play descriptions. What exists:
throw **depth** (air yards) and throw **side** (pass_location), which is where the ball went, not where the player lined up;
FTN screen / motion / play-action / designed flags; and 2023-25 targeted-route history (Evans: deep out/go/slant/curl;
Samuel: screen 21%, dig 18%, slant; Allen: curl/quick out; Kittle: quick out/dig/post), from the sim_v7 receiver breakdown.

## Phase 3-4: defenses before each game, and the matchup matrix

`out/defense_profiles.json` has every opponent before its SF game (season, last 5, last 3): by receiver position, throw
depth, throw side (WR), screens, blitz rate on targets, YPT, EPA/target, success, explosive and first-down rates, each next to
the league rate. Opponent adjustment: each target's EPA minus what the same offense did in that depth x side cell against
other defenses, shrunk with 30 pseudo-targets.

| Wk | Defense before the game | Proxy favored | Got the ball | Got the yards | Verdict |
|---|---|---|---|---|---|
| 11 MIN | Blitzed on 73% of targets (league 30%). Screens 8.5 YPT vs 5.4 (weak). Deep 11.8 vs 12.7 (not weak) | Samuel | Evans 7 vs 4 | Evans 109 vs 20 | **Contradicts.** Evans won on intermediate/short throws (66 + 43 yds), 5 of 7 vs the blitz. Samuel's 3 screens went for little against a screen-weak defense. SF led by 11 on average on dropbacks. |
| 12 SEA | WR 5.9 YPT vs 8.1; deep 7.2 vs 12.7; screens 3.9 vs 5.5 (strong everywhere) | Samuel | 8 vs 8 | Samuel 87 vs 39 | **Conversion, not allocation.** Evans 8 first reads from Jones, 4 catchable. Samuel 88 YAC. Evans' snaps were normal (67%). |
| 14 LA | Screens 6.9 YPT vs 5.5, EPA +0.10 vs -0.05 (weak); deep 9.1 vs 12.8 (strong) | Samuel | Samuel 8 vs 3 | Samuel 80 vs 18 | **Consistent.** 4 of Samuel's 8 were designed screens; only 1 first read. Evans 68% snaps, 3 targets all first reads. 52-yd catch = 65% of Samuel's yards (28 on the other 7). |

The proxy favored Samuel in all three games, so it does not discriminate between them. `out/matchup_matrix.csv`.

**Did Evans draw extra attention / bracket in LA?** Unknown: no 2026 coverage or bracket charting exists.

### Allen with a receiver missing (wk10, wk13)

| Wk | Missing | Snap % | Est. routes | Targets (share) | First reads (share of SF first reads) | Est. TPRR | Yds | SF targets |
|---|---|---|---|---|---|---|---|---|
| 10 | Evans | 48% | 17 | 7 (25%) | 4 (31%) | 0.41 | 61 | 28 |
| 11 | - | 57% | 16 | 4 (15%) | 3 (27%) | 0.25 | 38 | 26 |
| 12 | - (Jones) | 53% | 20 | 3 (9%) | 3 (11%) | 0.15 | 13 | 35 |
| 13 | Samuel | 63% | 24 | 7 (21%) | 5 (24%) | 0.29 | 99 | 33 |
| 14 | - | 50% | 17 | 3 (11%) | 3 (25%) | 0.18 | 29 | 27 |

Wk10 came from a higher target rate on the same routes; wk13 from more routes plus a higher rate. Team pass volume did not
rise (28 and 33 targets vs 26/35/27). Not every vacated target went to Allen: league-wide, tracked teammates absorb only
about a third of a newly vacated share and team targets fall by 2.6.

## Phase 5: coaching and QB

* **Script:** SF's first 15 plays gave Samuel 0-2 targets and Evans 0-3 in every game (`out/first15_script.csv`).
  No sign of a scripted Evans-vs-Samuel plan.
* **Designed touches** are the observable channel for Shanahan featuring Samuel (screens + designed runs). Only LA fits
  "featured vs a screen-weak defense"; MIN (also screen-weak) does not.
* **Purdy (2026, among targets to these five):** Kittle 30%, McCaffrey 26%, Evans 22%, Samuel 14%, Allen 9%.
  Evans gets 50% of Purdy's deep targets and 33% of third-down targets among them; Samuel's share rises against the blitz
  (18% vs 12%, screens). Mac Jones (wk12): Samuel 27%, Evans 24%, with Evans at 4.9 YPT. `out/qb_targeting.json`.
  Pressure is a proxy (QB hit or out of pocket); no per-play coverage shell exists for 2026.

## Phase 6: injury timeline

* **Evans:** right Achilles tendinitis since wk5 (SEA). Practiced limited/DNP; left wk6 MNF in Q3 (40% snaps). Missed wk7, 9,
  10 (bye wk8). Back wk11 (34 days), questionable/limited wk11-13, played wk14. 12/14 estimate: DNP (no practice held).
  No confirmed aggravation since wk6 is on record. Also played through broken ribs (wk3-7 reports).
* **Samuel:** hamstring, out wk6, 7, 9; back wk10. Right shoulder injured Q4 of wk12, out wk13, back wk14 (14 days).
  12/14 estimate: limited.
* **Windows:** Evans has played on 7-day rest four straight weeks; Thursday is 4 days. League sample for "questionable on a
  <= 5-day week" is n=5 and supports no conclusion. `out/injury_tests.json`.

## Phase 7: hypothesis tests (league, chronological)

Panel: every receiver-game 2024-2026 with >= 3 prior active games and prior share >= 5%. Pregame features use only prior weeks.
Fit on 2024-25 (n=5,255), scored on 2026 wk4-14 (n=1,905). Metric: target MAE given team targets; 95% CI by game bootstrap.

| Model | Held-out MAE | vs baseline | 95% CI | Verdict |
|---|---|---|---|---|
| M0 baseline usage (prior share) | 1.8036 | - | - | - |
| M1 + alignment/route proxy (H1) | 1.8038 | +0.0003 | -0.0016..+0.0021 | no gain |
| M3 + newly vacated share (H4) | 1.7959 | **-0.0077** | **-0.0136..-0.0017** | **small, real gain** |
| M4 + injury / return / short week (H3) | 1.8057 | +0.0022 | -0.0056..+0.0107 | no gain |
| M5 full interaction (H8) | 1.7984 | -0.0051 | -0.0144..+0.0050 | not better than M3 |

Coverage (M2) could not be fitted chronologically: 2026 has no per-play coverage, and the Sharp team rates are a single
Dec 1 snapshot (using them for earlier weeks would leak).

| Hypothesis | Test | Result | Status |
|---|---|---|---|
| H1 alignment vulnerability -> opportunity | WR-pair target split vs proxy | corr 0.023 dev (n=684), 0.011 held-out (n=245); MAE 0.1238 -> 0.1240 | rejected (alignment itself untestable) |
| H2 coverage/route compatibility -> efficiency | YPT gap vs proxy | corr 0.007 (n=747); 2023-25 coverage fit vs LAC ~0 for Evans/Samuel | not supported |
| H3 injury/recovery | returning after 2+ missed: -8.4 yds (CI -15.3..-1.4, n=89); Q played -5.5 (CI -11.9..0.9, n=130) | real on yards, adds nothing to targets; SF cases contradict | descriptive only |
| H4 personnel | M3 above; absorption ~33% by tracked teammates | supported, small | held-out supported |
| H5 QB preference | Purdy vs Jones splits above | wk12 Jones game explains Evans' conversion, n=1 | plausible, untestable |
| H6 script/volume | SF targets 26-35 in shared games; MIN blowout (+11) still went to Evans | no pattern in 3 games | not supported |
| H7 explosive variance | leader flips 43.8% (n=436) | the seesaw is the base rate | supported |
| H8 interaction | M5 | no gain beyond personnel | not supported |
| post-hoc: blitz-heavy D -> deeper WR | dev corr 0.049 (n=684), 2026 0.118 (n=245) | dev shows nothing | unvalidated; LAC blitzes little (23%) anyway |

Retrospective stories for weeks 11/12/14 exist for every hypothesis; only H4 and H7 survive out of sample.

## Phase 8: Chargers (weeks 1-14)

| Window | WR YPT | TE YPT | RB YPT | Deep (tgts, YPT) | Intermediate YPT | Screens YPT | Blitz on targets |
|---|---|---|---|---|---|---|---|
| Season (13 g) | 8.99 (lg 8.17) | **9.43** (lg 7.14) | 4.42 (lg 5.81) | 37, **15.4** (lg 12.5) | 10.6 | 5.9 (lg 5.5) | 23% (lg 31%) |
| Last 5 | 8.32 | **9.98** | 4.94 | 15, 8.7 | **12.3** | 7.4 | 24% |
| Last 3 | 8.72 | **9.48** | 5.58 | 8, 6.8 | **13.5** | 6.1 | 27% |

* Weak and stable: **tight ends**. Weak earlier, now closed: **deep balls**. Rising: **intermediate** throws. Strong: **RB receiving**.
* Coverage (Sharp, Dec 1): 74.9% zone, 13.2% man, 45% one-high / 50% two-high. Light blitz.
* Opponent receivers vs their own average (`out/lac_by_archetype.csv`, small n): intermediate possession WRs +10.2 (n=9),
  short TEs +7.6 (n=14), YAC/screen WRs +5.1 (n=4), vertical WRs -5.8 (n=7), contested-catch WRs -14.9 (n=6), backfield
  receivers -9.7 (n=12). Last 5: TEs +8.9 (n=11), WRs -0.5.
* Defensive injuries: LB Daiyan Henley out wk11-13 (knee), CB Tarheeb Still questionable wk11-13 (ankle), S Derwin James
  estimated limited this week (chargers.com). The TE weakness predates and survives these.

## Personnel scenarios (100k trials per method)

Every scenario ran through sim_v7 mc and gr, the spatial engine and DOOE (bias is a recalibration of mc, not a method).
Vacated targets are redistributed by sim_v7's `apply_workload` / `exclude` (team opportunity conserved, no double counting).
"Normal" = each player's share in games he was active since Allen arrived (Evans 0.198, Samuel 0.198); the engine default
dilutes Samuel to ~3.7 targets because of his missed games. "Reduced" = 0.65x, an assumed stress level from return-game
snap shares, not a measured effect. Scenario file `personnel_scenarios.json`; board `out/scenarios/board.md`.

Cells: sim_v7 mc mean targets / mean receiving yards (range of mean yards across the four methods).

| Scenario | Evans | Samuel | Allen | Kittle | McCaffrey | Watkins | SF named targets (mc / gr / sp / dooe) |
|---|---|---|---|---|---|---|---|
| S0_engine_default | 4.4 t / 41 y (41-49) | 3.7 t / 33 y (14-33) | 3.5 t / 33 y (27-34) | 4.9 t / 40 y (40-51) | 3.9 t / 27 y (27-46) | 1.9 t / 20 y (19-31) | 25.9 / 25.0 / 27.1 / 30.7 |
| S1_both_normal | 5.3 t / 49 y (49-74) | 5.3 t / 47 y (42-47) | 3.0 t / 28 y (17-30) | 4.2 t / 35 y (35-45) | 3.4 t / 23 y (23-30) | 1.6 t / 18 y (16-21) | 25.9 / 25.7 / 27.1 / 30.7 |
| S2_evans_reduced | 3.5 t / 32 y (32-48) | 5.3 t / 47 y (42-47) | 3.4 t / 32 y (18-35) | 4.7 t / 39 y (39-50) | 3.8 t / 26 y (26-34) | 1.8 t / 20 y (20-24) | 25.9 / 25.4 / 27.1 / 30.7 |
| S3_evans_inactive | out | 5.4 t / 48 y (42-48) | 4.0 t / 37 y (18-43) | 5.6 t / 46 y (46-56) | 4.5 t / 30 y (30-35) | 2.2 t / 23 y (23-26) | 25.6 / 21.8 / 27.0 / 30.5 |
| S4_samuel_reduced | 5.3 t / 49 y (49-74) | 3.4 t / 30 y (27-30) | 3.4 t / 31 y (18-33) | 4.7 t / 39 y (39-50) | 3.8 t / 26 y (26-34) | 1.8 t / 20 y (18-24) | 25.9 / 25.4 / 27.1 / 30.7 |
| S5_samuel_inactive | 5.3 t / 49 y (49-75) | out | 4.1 t / 38 y (20-39) | 5.7 t / 47 y (47-55) | 4.6 t / 31 y (31-38) | 2.2 t / 24 y (21-26) | 26.0 / 23.2 / 27.0 / 30.7 |
| S6_both_limited | 3.5 t / 32 y (32-48) | 3.5 t / 31 y (27-31) | 3.8 t / 35 y (20-38) | 5.2 t / 43 y (43-56) | 4.2 t / 29 y (29-37) | 2.0 t / 22 y (21-26) | 26.0 / 25.1 / 27.1 / 30.6 |
| S7_both_inactive | out | out | 4.4 t / 41 y (27-51) | 6.1 t / 50 y (50-68) | 4.9 t / 34 y (34-46) | 2.4 t / 26 y (26-31) | 22.2 / 19.2 / 27.0 / 30.5 |

**Verification (do projections respond to personnel?):** yes, in the right direction in every method: an inactive or
limited Evans moves targets to Samuel, Allen, Kittle and McCaffrey, and vice versa; Purdy's pass attempts stay at 28.7 (mc)
in every scenario. **How much** of a vacated share reaches named teammates differs by method, and that is the main
uncertainty. Evans out (S3 vs S1): mc moves 5.0 of his 5.3 targets to named SF receivers (94%); GR moves 1.7 of 5.6 (30%),
the rest going to the unlisted "other" bucket. Both out (S7, no workload anchor): mc keeps 65% with named receivers, GR 42%.
League data (174 team-games) says tracked teammates absorb about 33%, and team targets fall by about 2.6. So mc likely
over-feeds Allen/Kittle when someone is inactive, and GR is closer to the league rate. Spatial and DOOE inherit the frozen
sim_v7 mc opportunity and barely move total volume.

## Zone method (Rico, 12-15 afternoon)

Rico's method: Purdy's throw zones over his last 7 starts, who got the targets in each zone, NGS
on top, then the Chargers' zones weeks 1-14. A zone is where the ball was thrown (nflverse
`pass_length` short/deep x `pass_location` left/middle/right), not where the receiver lined up.
Script: `zones.py`, outputs in `out/zones/`.

**Purdy, wk 6, 7, 9, 10, 11, 13, 14 (204 targets).** Short left 35% (7.6 YPT), short right 32%
(8.9), short middle 17% (8.0), deep left 7% (13.5), deep middle 6% (19.2), deep right 3% (19.3).
84% short vs league 81%; deep right 2.9% vs 7.6% league.

**Who got them (targets in those games).** Kittle 46 (39 short, 7 deep), McCaffrey 39 (all but 1
short), Evans 21 in 4 games (8 deep, the most deep of anyone with Watkins), Allen 21 in 4 games
(3 deep; short right 10), Samuel 14 in 3 games (12 short). Season zone mix: Evans 35% deep,
Kittle 18%, Allen 13%, Samuel 7%, McCaffrey 1%.

**NGS (weekly, through wk13; per-route data isn't public).** Purdy-start weeks, target-weighted:
Evans aDOT 13.8, separation 2.6; Allen aDOT 11.2, separation 4.0; Kittle aDOT 8.5, separation 3.3.
Samuel only reaches the NGS qualifying cut in wk1, 4 and 12 (aDOT 1.3-3.3, separation 3.6-4.7).
NGS publishes no routes-run counts per player, so routes can't be correlated play by play.

**Chargers defense, wk1-14 (380 targets), opponent-adjusted YPT vs expectation, rank of 32 (1 = worst).**

| Zone | Tgts | YPT | League | Adj | Rank | Last 5 YPT (tgts) |
|---|---|---|---|---|---|---|
| deep middle | 14 | 19.2 | 14.3 | +1.86 | 4 | 22.9 (8) |
| deep right | 32 | 15.2 | 12.1 | +1.64 | 7 | 11.4 (16) |
| deep left | 17 | 13.2 | 11.7 | +0.55 | 12 | 7.0 (5) |
| short left | 110 | 6.8 | 6.1 | +0.51 | 8 | 7.6 (43) |
| short right | 117 | 6.3 | 6.1 | +0.01 | 14 | 6.1 (38) |
| short middle | 90 | 6.9 | 7.4 | -0.43 | 22 | 6.4 (45) |

Deep zones combined: LAC is the 3rd most deep-vulnerable defense (after BAL, MIA). By position:
WRs deep middle 19.9 YPT (lg 14.2) and deep right 15.1 (12.3); TEs short middle 9.6 (7.4) and deep
right 17.9 on 7; RBs short middle 2.1 (5.8), a strength.

**Fit for SF.** Zone-match (receiver's zone mix x LAC adjusted YPT): Evans +0.55 YPT, Kittle +0.30,
Allen +0.22, Samuel +0.21, McCaffrey +0.11. Evans is the best zone fit because he's the only one
who gets deep targets, and LAC leaks deep. The catch: the deepest leak (deep right) is the zone
Purdy throws to least.

**Does the method work? Walk-forward, priors only.**
- Zone-match vs yards over the receiver's own baseline: dev 2024-25 corr 0.022 (CI -0.013..0.063,
  n=3,420); held-out 2026 corr 0.046 (CI -0.018..0.111, n=1,136). Not significant.
- Picking the best-match receiver among a team's top 3: 48.4% (dev, n=865) and 48.5% (2026,
  n=301) beat the others. Coin flip.
- Rico's vertical-threat version: deep-heavy receivers (30%+ deep) vs the most deep-vulnerable
  third of defenses gained +1.5 yds (dev, CI -2.9..5.8) and +5.9 yds (2026, CI -2.3..14.4) over
  the rest. Same direction both times, neither proven.
- SF 2026: the best-match receiver led SF in yards in 6 of 8 multi-receiver games (wk 4, 5, 6, 12,
  13, 14; missed wk10 DAL and wk11 MIN). Evans' yards over baseline tracked opponent deep
  vulnerability at corr 0.80 over 7 games; his three worst (wk12 SEA, wk13 NYG, wk14 LA) were vs his
  three most deep-strong opponents, though wk12 was Mac Jones and Samuel was back.

**Slot vs outside.** Still not testable: throw side isn't alignment, and no free 2026 source has
slot/outside per play. Middle-of-field throws are the nearest proxy (LAC is good there).

Lessons RZ-2026-12-15-01..03 in `research/learning_memory/research_intake/receiver_zones_2026-12-15.json`
(available_at 20:10Z, weight 0, mandatory for SF/LAC).

## Ghost6 learning integration

* Audit first: existing receiving modules reused, nothing duplicated. Projections stay in sim_v7 (`--personnel`),
  spatial and DOOE; the receiver breakdown supplies 2023-25 route/coverage history; `engines/receiver_redistribution.py`
  holds only the research measurements (ledger, pregame defense cells, compatibility, archetypes, redistribution, tests).
* 8 lessons in `research/learning_memory/research_intake/receiver_redistribution_2026-12-15.json` (ids RR-2026-12-15-01..08,
  each with evidence sources, applicability, supporting and contradicting cases, validation status, timestamp, version).
  All recall-only, numeric weight 0, quarantined. `python -m ghost6 ingest` now also reads committed intake files
  (`ghost6/intake.py: ingest_local_intakes`), so the scheduled reliability job ingests them after merge.
* Mandatory recall verified: the lessons are returned as mandatory for 2026_15_SF_LAC on all 7 protected entrypoints
  (`ghost6/tests/test_receiver_redistribution_intake.py`), are invisible before their timestamp, and are not recalled for
  unrelated games. The 100k runs here show `external=7 mandatory=[RR-01..07]` in every sim_v7 recall receipt (lesson 08 was
  added after the runs).
* Production eligibility: **none.** The one held-out-supported mechanism (newly vacated share) is already how sim_v7
  handles inactives.

## Missing data

* 2026 per-play alignment, routes run, route type, coverage shell, coverage assignment, bracket/double coverage, route
  speed and separation after week 9 (NGS public weekly stops at wk9): not available free.
* Routes run: estimated from snaps.
* Injury reports: nflverse file covers wk1-13; wk14 and this week from news. No 2024 injury file in the repo (H3 uses 2025-26).
* Sharp coverage rates are a single Dec 1 snapshot.
* Thursday final injury designations and inactives: not out yet.

## Re-run

Zone method: `python research/receiver_seesaw_2026-12-15/zones.py` (~25 s).


```
python research/receiver_seesaw_2026-12-15/run.py                 # ~7 min (league panel); --from-panel reuses it
GHOST6_STATE_DIR=<store after `python -m ghost6 ingest`> bash research/receiver_seesaw_2026-12-15/run_scenarios.sh runs/sf_lac_seesaw_<stamp>   # ~40 min
python research/receiver_seesaw_2026-12-15/summarize_scenarios.py runs/sf_lac_seesaw_<stamp> research/receiver_seesaw_2026-12-15/out/scenarios
python research/receiver_seesaw_2026-12-15/board.py research/receiver_seesaw_2026-12-15/out/scenarios
python -m pytest -q engines/tests/test_receiver_redistribution.py ghost6/tests/test_receiver_redistribution_intake.py
```

Sources: nflverse pbp / FTN charting / snaps / injuries / rosters (2024-2026), official gamebooks (`data/gamebooks/2026`),
NFL.com week-15 schedule, Sharp coverage snapshot, Rico's ESPN screenshots;
[NBC Sports: Evans expected to play wk14](https://www.nbcsports.com/fantasy/football/player-news/2026-12-13/49ers-expecting-mike-evans-achilles-to-play),
[NBC Sports: Samuel limited Monday](https://www.nbcsports.com/fantasy/football/player-news/2026-12-14/deebo-shoulder-listed-as-limited-on-monday),
[RotoWire: Evans DNP estimate](https://www.rotowire.com/football/headlines/mike-evans-injury-logs-dnp-on-practice-estimate-653271),
[ABC7: Evans exits wk6 with Achilles](https://abc7news.com/post/49ers-rule-mike-evans-due-achilles-injury/19957736/),
[Chargers.com wk15 injury report](https://www.chargers.com/news/49ers-injury-report-derwin-james-week-15).
