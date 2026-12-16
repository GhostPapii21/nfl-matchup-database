# P1 league-wide player archetype intelligence (BNRN-28)

**Research only. Not validated. Not betting advice.** projection_ready=false. production_weight=0.0 on every row.
Production weights unchanged. Shared ledger (data/learning-state) not written. Ghost6 memory not written. No Odds API
pulls, no paid PFF, no paywall bypass. pregame/*.py, tools/receiver_tier_scorer.py and tools/sunday_sim_orchestrator.py
not touched. No game marked learning-complete.

Stacked on draft PR #323 (Phase 5, 8009309f). Covers the handoff sections "P1: League-wide player archetype intelligence",
"P1: Wide receiver intelligence", "P1: Running back intelligence", "P1: Tight end intelligence" and "P1: Defensive injury
intelligence 2.0". Breakout challenger re-scoring is out of scope (Phase 5 froze the Wk15-18 shadow challengers).

Rebuild: python3 research/p1_player_archetypes_20261216/run.py (about 10 s, offline). Tests:
python3 -m pytest -q research/p1_player_archetypes_20261216/test_p1_archetypes.py (8 pass).

## Sources reused (no new downloads)
| Source (repo path under data/historical/nflverse unless noted) | Used for |
|---|---|
| pbp_2026_w1_14_pulled_20261216T0051ET.parquet | targets, air yards, target direction/depth, YAC, xYAC, carries, run direction, down/distance, field position, score |
| ftn_charting_2026_pulled_20261216T0641Z.parquet (FTN via nflverse) | first read / designed / checkdown (read_thrown), catchable, contested, drop, screen, motion, play action, blitzers, box count, out-of-pocket |
| snaps_2026_pulled_20261215T1217Z.parquet | offensive snap share (labelled route-participation **proxy**), defensive regulars |
| pfr_advstats/advstats_week_{rec,rush,def}_2026_pulled_20261214T0658Z.parquet | broken tackles, yards before/after contact, per-defender targets/yards/TD allowed, pressures, tackles |
| charting/ngs_receiving_pulled_20261210T0509Z.parquet | NGS separation / cushion / YAC over expected (evidence only; qualifying receivers, through wk13) |
| roster_weekly_2026_pulled_20261215T1956Z.parquet, depth_charts_2026.parquet | positions, defensive depth labels (ESPN snapshots end 2026-10-09) |
| injuries/injuries_2026_pulled_20261216T0350Z.parquet | official reports wk1-14. **Same file and sha256 (6f133331...) as PR #316**, copied onto this branch so the build runs here |
| analysis/receiver_breakdown/history_route_coverage_2023_25.csv | prior-season targeted route tree and man/zone, one-high/two-high edges (attached as history; no 2026 equivalent) |
| PR #316 engines/matchup12/edge_layer.py def_injury() | the regular definition (>= 50% snaps over the defense's last 3 games, Out/Doubtful) is reused unchanged in Defensive Injury 2.0 |
| research/breakout_3160_program (box, not in repo) | selections_3160_all60.csv and unselected_breakouts_64.csv, read for the TE precision/recall and the def-injury contributor audit |

Checked and **not** used: #313 defense_role_audit_w1_14.json (target-share role allowances; complementary, not alignment);
#314 receiver seesaw and #316/#317 grid engines (not on this stack; nothing re-implemented: no zone grid here);
analysis/receiver_breakdown/coverage_snapshots.csv (team man/zone through wk8; team-level, not per play);
data/scheme_profiles/2026 (team play counts; no player archetypes). No existing archetype module was found, so this is
a new research module, not a second engine: it emits tables only and nothing reads them.

## Method
- **Point in time.** A profile "as of week W" uses 2026 games with week < W only. Versions exist for W = 5..15 (3,971
  rows, 410 players). W = 15 is the current pregame version. A test rebuilds weeks 8 and 12 from sources truncated to
  weeks < W and gets identical scores.
- **Who is profiled.** Every WR/TE/RB with 10+ targets+carries or 25%+ average snap share before W, judged by role, not
  depth-chart position. Thin players stay listed with a thin_reason.
- **Scores.** Each feature is a shrunk rate (k pseudo-counts toward the position pool). The archetype score is the
  weighted mean of within-position percentiles, then shrunk toward 0.5 by evidence n/(n+k). Status: member >= 0.65,
  partial 0.55-0.65, non_member, or insufficient_evidence when n is below the archetype minimum (thin data can never be a
  member). Multi-label: a player can hold any number of memberships.

| Archetype | Pos | Evidence (all 2026, weeks < W) |
|---|---|---|
| deep_threat | WR | 20+ air-yard target rate, aDOT, team air-yard share, 20+ yd receptions per target, FTN catchable rate |
| possession | WR | 0-14 air-yard target rate, 3rd/4th-down target share, first downs per target, catch rate on catchable, target consistency (1-CV, last 6), first-read share |
| yac | WR, TE | YAC/rec, YAC over nflverse xYAC, screen rate, behind-LOS rate, PFR broken tackles/rec, motion rate |
| contested | WR | FTN contested-target rate, contested catch rate, end-zone target share, left/right **target direction** rate (not alignment) |
| red_zone | WR, TE | inside-20 target share, end-zone target share, TD per target, contested rate |
| designed_touch | WR | FTN designed-read rate, screen rate, behind-LOS rate, motion |
| intermediate_technician | WR | 10-19 air-yard rate, first downs per target, catch on catchable, aDOT closeness to 11 |
| primary_volume | WR, TE | target share, first-read share, snap share, air-yard share |
| vertical_seam_dest | TE | middle-of-field 10+ air-yard **target destination** rate, aDOT, air share, explosive receptions (destination, not a charted seam route) |
| possession_safety_valve | TE | short rate, 3rd-down share, catch on catchable, pressure-proxy target rate, checkdown and blitz target rates |
| blocking_first_proxy | TE | high snap share with low targets per snap, play-action rate (no blocking charting) |
| power | RB | short-yardage (3rd/4th, <= 2) and goal-line (inside 5) carry shares, short-yardage conversion, yards after contact, broken tackles, middle run direction |
| explosive | RB | 10+/15+/20+ run rates, stuff rate (inverse), share of yards from 15+ runs |
| receiving_back | RB | targets per snap, target share, share of team RB targets, yards/target, screen and checkdown rates |
| three_down_workhorse | RB | carry share, snap share, share of RB 3rd-down touches, target share, goal-line share, script resilience (lead vs trail carry share) |
| RB situational (rules) | RB | short-yardage, goal-line, passing-down specialists, change of pace, committee back, closing-game runner (Q4 lead >= 8) |
| secondary_beneficiary_history | all | target share up >= 5 pp in a game a primary receiver missed (observed history) |

**Not classifiable (no 2026 source):** slot_separator, boundary_possession, versatile_multi_alignment (no pre-snap
alignment), inline_blocking_receiving and move_detached TE (no TE alignment / blocking), zone_runner (no blocking-concept
charting). These fields are null with status not_classifiable. Middle-field targets are never used as slot proof.

## Coverage
- 32/32 teams have WR, TE and RB profiles. Current (as of wk15): 404 players (180 WR, 104 TE, 120 RB).
- Thin-data players kept with reason: 118 (43 WR, 45 TE, 30 RB).
- Members now (wk15): primary_volume 75, red_zone 45, designed_touch 34, three_down_workhorse 33, yac 30, possession 23,
  deep_threat 22, blocking_first_proxy 19, explosive 17, contested 15, intermediate_technician 14, vertical_seam_dest 13,
  receiving_back 13, power 12, possession_safety_valve 1.
- Week-to-week member retention 0.79-0.99 (possession_safety_valve 0.79, intermediate_technician 0.84, the rest >= 0.91).
- Missing fields (share of current rows): NGS separation 54% of all rows, 34% of WR/TE (qualifying receivers only, ends
  wk13); PFR yards after contact 49% of all rows but 5% of RBs (null for players without carries); FTN box average 3% of
  RBs; 2023-25 route tree 17% (rookies/new players); own injury status 100% (wk15 report not published at build time).

## WR intelligence
- **Route intelligence.** Only sources actually in the repo: FTN play flags and pbp target depth/direction for 2026, and
  the 2023-25 targeted-route trees. Total routes, route participation, routes by concept, targets per route, YPRR, first-read
  share as a route denominator, and alignment splits are **not available for 2026** (no free source; PFF/NGS Pro paywalled).
  Snap share is labelled as the route-participation proxy. Pre-snap alignment, route, target destination, catch location and
  outcome are kept separate; only target destination (pass_location, air yards) and outcome are measured.
- **QB-specific allocation** (qb_target_allocation_thru_wk14.csv.gz, 46 QBs with 60+ targets): shares by third down, red
  zone, short/intermediate/deep, left/middle/right, blitz, pressure proxy, clean proxy, first read, progression, designed,
  checkdown, leading/trailing 7+, and catchable-only, each with the share under other QBs on the same team. Man/zone splits
  are not computable for 2026.
- **QB changes alter rankings:** 19 QB pairs on the same team; the top target changed in 10 (e.g. BAL Brissett->Jackson
  Flowers->Andrews; LV Mendoza->Cousins Jeanty->Bowers, Spearman -0.31; PHI Hurts->McKee D. Smith->Lemon, Spearman 0.06;
  NYG McCarthy->Winston Nabers->Likely). Retrospective description of games already played.
- **Unsuccessful targets** (4,151 charted incompletions, throw-aways excluded): 544 receiver drops, 3,199 not catchable per
  FTN, 408 catchable-not-dropped (defense execution), 1,153 with the pressure proxy (overlapping tag). FTN's catchable flag
  is strict, so "not catchable" is mostly but not purely QB delivery.
- **Opportunity migration** (46 team-games where a primary WR/TE with an 18%+ prior share did not play; mean vacated share
  0.223). Team targets fell 3.6 per game and team carries rose 2.7 vs baseline. Mean share of the vacated targets by role:
  WR4+ (collectively, 2-5 depth WRs per event) 0.64, unlisted/new players 0.33, WR3 0.10, TE1 0.05, RB2+ 0.05, WR2 0.01,
  RB1 -0.09. Medians: WR2 -0.02, WR3 -0.02, WR4+ 0.56. The WR2 average hides big swings (McMillan +20 pp wk4, Lamb +16 pp
  wk9, Meyers +29 pp wk14). Noise check: the largest single-player share gain is >= 11 pp in 65% of placebo team-games and
  96% of absence games (medians 0.12 vs 0.19), so absence games move shares beyond noise, but one-game jumps for a named
  player are not reliable on their own. Conclusion: vacated targets are not inherited by one named receiver; much of
  the redistribution goes to depth receivers and fewer team passes. This is an empirical table for engines/sim_v7/gr_workload.py
  (PR #313) to consider, at zero weight. Shadow, coverage attention, formation and personnel triggers are untestable.
- **Production mechanism** fields per player: targets, catchable targets, receptions, air-yard yards, YAC yards, explosive
  receptions, red-zone and end-zone targets per game, explosive-yard dependency, and breakout_path. Currently 28 receivers are
  single_explosive_dependent (45%+ of yards from 20+ yard catches and median game well below mean, e.g. Christian Watson,
  Jalen Coker, Malachi Fields, Davante Adams, Jerry Jeudy), 75 have multiple_repeatable_paths and 93 one path.

## RB intelligence
- Archetypes above. Line vs front evidence that exists: FTN box count per carry, light (<= 6) and heavy (>= 8) box rate and
  yards, PFR yards before/after contact, stuff and explosive rates; defense side in defense_te_rb_allowances_asof_wk15.csv
  (YPC, stuff rate forced, 10+ run rate, box used, yards before contact allowed, RB targets allowed). Not available:
  individual OL grades or availability by position (snaps exist but no OL grading was built), blocking concepts, defensive
  front alignment, gap integrity, personnel. Run direction is not used as a blocking concept.
- Situational labels now: committee back 58, change of pace 23, closing-game runner 20, passing-down specialist 6,
  goal-line specialist 5, short-yardage specialist 2.
- Rushing/receiving joint simulation: not changed here; the profile carries separate rushing and receiving fields for the
  existing joint framework.

## TE intelligence and why prior models under-selected TEs (descriptive, 2026 wk9-14 in-sample)
- The 31/60 candidate selected 0 TEs; 6 TE breakouts went unselected. In-sample precision/recall: WR 13/28 = 0.46, recall
  0.26; RB 18/32 = 0.56, recall 0.47; TE precision undefined, recall 0/6.
- Base rates among profiled players: TE 6/331 = 1.8% vs WR 8.4%, RB 10.0%. Even with a 20%+ prior target share, TE 2/25 = 8%
  vs WR 33/151 = 22%; 90th-percentile receiving yards 71 (TE) vs 145 (WR). Wk1-14: 8 TE games over 110 yards vs 87 WR.
  Only ~4 TEs a week carry a 20%+ prior target share.
- Reading: the shared bar (110 yards or 22 PPR) is much rarer for TEs, so an is_te logistic term pushes TEs down and none
  reaches the top 10. Zero TE false positives comes from zero selections, not skill. 4 of the 6 TE breakouts had a pregame
  vertical_seam_dest score >= 0.73 (Bowers wk9, Likely wk10, Kelce wk11 and wk14); Waller (0.62) and Tremble (0.35) did
  not. vertical_seam_dest members broke out 4/55 player-weeks (7.3%) vs 2/203 (1.0%) for the rest. Small n, in-sample.
- TE matchup context for wk15: te_matchup_context_wk15.csv (opponent TE targets, yards, YPT, middle-10+ share and red-zone
  targets allowed relative to league). Inline vs detached vulnerability and LB vs safety coverage are not available.

## Defensive Injury Intelligence 2.0
- Which injuries were behind the 31/60 def_injury_boost: 13 boosted selections (7 hits). Secondary boosts 3 (Lamb wk9 hit,
  St. Brown wk10 hit, Tate wk11 miss); front-seven boosts 10. Mapped to 2.0 responsibilities in
  def_injury_3160_contributors_in_sample.csv; 2.0 would have tagged 10 of the 13 (5 hits) and not tagged Javonte Williams
  wk9 (hit), Tuten wk10 (miss), London wk13 (hit).
- 141 missing-regular rows in weeks 5-14 by responsibility: coverage LB 32, boundary CB 28, edge 19, box safety 16, deep
  safety 12, primary tackler 12, interior DT 9, run-stop LB 8, nickel CB 5. Each row has the defender's history (targets,
  shrunk yards/target, tackles, pressures), his replacement, the replacement-quality delta, and "personnel/scheme change:
  unknown". 122 labels come from ESPN depth snapshots plus usage and 19 from roster position plus usage. The snapshots end
  2026-10-09, so later labels are stale-snapshot proxies.
- Beneficiaries are tagged only when the offensive player is an archetype member (>= 0.65) that matches the responsibility
  (pre-registered map), has enough opportunity (WR/TE 15%+ target share, RB 35%+ carry share or 8%+ target share for
  receiving backs) and has QB-tendency support (the last-game starter's percentile >= 0.40 on the relevant throw type).
  Near-misses are listed with their reasons. Weeks 5-14: 73 tagged player-weeks broke out 11 times (15.1%) vs 60
  listed-not-tagged with 8 (13.3%). Relevant-player base rates in weeks 9-14: RB 10%, WR 8.4%, TE 1.8%. That is a small
  in-sample difference. Week 15 is not run because its report is not published yet.

## Descriptive archetype vs breakout link (2026 wk9-14, IN-SAMPLE, not validation)
archetype_outcome_link_wk9_14_in_sample.csv. Members break out more often than non-members for most archetypes (e.g. WR
primary_volume 18.5% vs 3.8%, RB three_down_workhorse 23.1% vs 3.6%, WR intermediate_technician 25.9% vs 8.1%), mostly
because membership tracks volume. WR designed_touch is lower (7.4% vs 10.9%) and TE blocking_first_proxy is 0/55. None of
this is a validated predictor; all fields carry zero production weight.

## Files (out/)
profiles_by_week.csv.gz, profiles_current_asof_wk15.csv, teams/<TEAM>.md (32), qb_target_allocation_thru_wk14.csv.gz,
qb_change_receiver_rankings.csv, unsuccessful_target_attribution_thru_wk14.csv, opportunity_migration_events.csv.gz,
defense_te_rb_allowances_asof_wk15.csv, te_matchup_context_wk15.csv, te_underselection_descriptive.json,
defender_responsibilities_asof_wk15.csv, def_injury2_missing_defenders_wk5_14.csv, def_injury2_beneficiary_board_wk5_14.csv,
def_injury_3160_contributors_in_sample.csv, archetype_outcome_link_wk9_14_in_sample.csv, coverage_report.json (counts, gaps,
missing-field reasons, source sha256s).

## Gaps / blockers
No 2026 alignment, route-level, per-play coverage, pressure, personnel, blocking-concept, CB-shadow or coordinator data in
any free repo source. PFF, NGS Pro, FTN Data Suite, Reception Perception and SumerSports route data need paid access, which was
not used. ESPN depth snapshots stop at 2026-10-09. The week 15 injury report was not out at build time. The 31/60 program
folder lives on the box, not in the repo, so the two audits that read it skip when it is missing.
