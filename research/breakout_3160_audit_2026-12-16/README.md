# Breakout 31/60 audit and path to 40/60 (2026-12-16)

**Official target, set by Rico 2026-12-16 13:54Z: 37/60 (61.7%), the ceiling.** That is what perfect knowledge of targets and carries reaches on 2026 wk9-14 (section 7), so it is also the cap. The model is at 31/60 in-sample. The path to 37 is cutting opportunity error roughly in half. Weeks 15-18 are scored against 37/60 = 61.7% (`breakout_scoreboard.TARGET`; frozen configs and their hash unchanged).

**Research only.** projection_ready=false, production_weight=0. Nothing here changes a live projection.

Breakout definition and top-10-per-week count are unchanged (`engines/matchup12/usage.py`: WR/TE rec yds > 110 or PPR > 22; RB scrimmage > 130 with a TD, or PPR > 22).

## 1. The 31/60 is reproduced exactly
`scripts/repro.py` (~1 min). Candidate = PR #316 champion (BASE + volume + efficiency) + defensive-injury boost (`dib_secondary`, `dib_front`, `dib_lb_checkdown`), walk-forward logistic refit on 2026 weeks < w.

| Config | 2026 wk9-14 | weekly | 2025 wk9-18 (same config) |
|---|---|---|---|
| Usage baseline | 23/60 | 3,4,3,6,2,5 | 28/100 |
| Champion (vol+eff) | 29/60 | 3,6,5,8,2,5 | 29/100 |
| **Candidate (+def injury)** | **31/60** | **4,6,5,8,2,6** | **29/100** |

Dedup of the 31 duplicate prop-join rows does not change the count. The candidate was picked after seeing 2026 wk9-14, so 31/60 is in-sample. On 2025 the same config is 29/100.

## 2. Perfect-information ceiling (isolated diagnostic, future data, never used pre-game)
`scripts/oracle.py`. The candidate plus the player's *actual* game value:

| Added actual value | 2026 /60 | 2025 /100 |
|---|---|---|
| none (candidate) | 31 | 29 |
| actual targets | 37 | 51 |
| actual targets + carries | 37 | 50 |
| actual team plays (script/pace) | 33 | 31 |
| actual snap % | 31 | 31 |
| actual 20+ yd catches | 41 | 56 |
| targets + carries + 20+ yd catches | 43 | 64 |

Knowing every player's exact targets and carries before kickoff would reach about 37/60. 40/60 needs knowledge of who breaks a long catch, which no pre-game source has.

## 3. The 29 misses (2026 candidate picks)
Picks: 32 RB (18 hits), 28 WR (13 hits), 0 TE. TE breakouts were 6 of 94 in wk9-14.
- 10 volume short (under 75% of expected touches): Gibbs W9, London W9, Warren W10/W11, Tate W11, Chase W12, Brown W12, JSN W13, DeVonta Smith W14, Robinson W14.
- 10 got the volume but no yards/TD (variance): e.g. St. Brown W9/W13, Lamb W10, Walker W13/W14, Pollard W11 (110 rush yds, no TD).
- 9 slightly short and inefficient.
- 6 misses were within 20% of the threshold.
See `out/cand_misses_2026.csv`.

## 4. FanDuel prop lines in 2026 were mostly missing or stale
The market-edge layer used `quotes_props.csv.gz` only: wk10 had 1 game, wk14 had 2 games with lines 72-140 h old, wk9 lines were ~29 h old. `scripts/lines_hist.py` walks every git version of `pregame/direct_lines/` (4,130 file versions) and `merge_lines.py` keeps the latest line before kickoff. New coverage: wk11 13 games (2.7 h median before KO), wk12 16 (1.4 h), wk13 14 (0.15 h), wk14 15 (3.5 h). Wk10 still 1 game and wk9 still ~29 h old: not recoverable from the repo.

## 5. Challengers: chosen on 2025, checked once on 2026
`scripts/challengers.py` (~6 min). Selection rule fixed in advance: best 2025 wk9-18 count wins.

| Challenger | 2025 dev /100 | 2026 /60 |
|---|---|---|
| A candidate | 29 | 31 |
| B candidate + prop lines | 40 | 26 |
| C B, trained on 2025 + 2026 prior weeks | 40 | 30 |
| C2 candidate, pooled training | 29 | 28 |
| M market (usage + team total + win prob + props) | 41 | 28 |
| M2 market, pooled | 41 | 28 |
| D avg(candidate, market) | **42** | 28 |
| E avg(candidate, market pooled) | **42** | 29 |
| G avg(candidate, C) | 38 | 28 |

Every 2026 result sits in 26-31; the binomial SD on 60 picks is ~3.9 hits. The 2025 winner (D/E) gives 28-29 on 2026. Nothing reaches 33.

## Verdict
- 40/60 is not reachable with pre-game information; perfect knowledge of targets and carries tops out near 37.
- A realistic target is ~30-33/60 (50-55%), and only prospective Weeks 15-18 can show it.
- The most promising lever is fresh FanDuel props captured after inactives (2025's 12-minute lines moved 28 -> 41/100). 2026's capture was too patchy to test that properly.

## 6. What was put in place for the 34/60 ask (2026-12-16 PM)
- **Post-inactives prop capture.** On Sunday of Week 14 GitHub silently skipped every scheduled pre-kickoff pull (`nfl-direct-lines` ran at 13:28Z and then not again until Monday), so the newest Week 14 lines were 3.5 h old. New Render cron `nfl-postinactive-prop-capture` (crn-dch8ufjl550s739eu2j0, every 15 min, Virginia) runs `python -m tools.capture_postinactive_props`: it acts only when a game kicks off in 15-95 min, which is after inactives, pulls FanDuel, and appends to branch `data/prop-captures` (never overwrites). Needs `PROP_CAPTURE_TOKEN` (Contents read/write on this repo) set on the cron.
- **Line history.** `python -m engines.matchup12.line_history --season 2026` merges quotes_props, every git version of pregame/direct_lines, and data/prop-captures, keeping the last quote before kickoff. `edge_layer.attach_props(..., lines=...)` accepts it.
- **Frozen scoreboard.** `python -m engines.matchup12.breakout_scoreboard --end N` scores A (31/60 champion), C (champion + props, pooled 2025 training) and E (avg of champion and pooled market model) top-10 per week. SPEC hash `bb040af4b846949f117cacba852af846a8f06f49927690ab303848712ed6f737`; the script refuses to run if the spec changes. Retrospective wk9-14: A 31, C 30, E 29. Weeks 15-18 are the prospective test (40 picks; SD about 3 hits).
- **Tested and dropped:** position-specific line terms (2025 33/100 vs 42 for E).
- **Not supported yet:** 34/60. No pre-registered method reaches it on 2026 data, and the 2025-first winner scores 29.

## 7. Explosive play and opportunity brief, Phases 1-2 (2026-12-16 PM)

### Phase 1: what evidence exists (as of 12-16)
| Source | Seasons / weeks | Kind |
|---|---|---|
| nflverse play-by-play | 2018-2025, 2026 wk1-14 | observed |
| FTN charting (read_thrown: first read / 2nd read / checkdown / designed / scramble drill; catchable, contested, drop, motion, play action, screen, RPO, box, rushers, blitzers) | 2023-2025, 2026 wk1-14 | observed (charted) |
| nflverse participation (all 22 on field, formation, personnel, targeted receiver's route, man/zone and coverage type ~49% of plays, pressure, time to throw) | 2023-2025 only | observed; **no 2026 release** |
| NGS weekly passing / receiving / rushing | 2016-2026 wk14 | observed aggregates |
| Official injury report (nflverse) | 2024, 2026 through wk14 | observed |
| PFR advanced stats, NFL gamebooks 2026 | per memory notes | observed |
| Week 14 film | sampled frames, 0 of 292 coverage assignments determined | not usable for coverage/route features |
| Route participation 2026 | none weekly. Snap % and on-field-on-dropbacks are **proxies** | proxy |
| Receiver alignment 2026 | none | missing |
New source found: SumerSports' public WR page lists 2026 season-to-date routes run, targets per route and YPRR. It has season totals only, so it gives no point-in-time history unless a dated snapshot is taken weekly from now on (terms of use not yet checked).

### Phase 2: opportunity elasticity (`scripts/opp1.py`, `scripts/opp2.py`)
Current error on wk9+: targets MAE 1.5 per player-game (both seasons), RB carries MAE 3.3.
Shrink each player's target and carry error by a fraction λ (diagnostic only, it uses actual values):

| λ | 0 | 0.25 | 0.5 | 0.75 | 1 |
|---|---|---|---|---|---|
| 2026 /60 | 31 | 32 | 37 | 37 | 37 |
| 2025 /100 | 29 | 49 | 53 | 52 | 51 |

In 2026, cutting opportunity error in half is worth about +6 hits, and after that more volume accuracy adds nothing. Getting from 37 to 40 needs the explosive play itself.

Tested on the candidate (2025 first, then 2026):
| Addition | 2025 /100 | 2026 /60 |
|---|---|---|
| none | 29 | 31 |
| FTN read-type shares (first read, designed, checkdown, progression, catchable rate; L7 as-of) | 28 | 30 |
| first read + designed only | 30 | 29 |
| team-conserved targets/carries | 29 | 30 |
| within-team expected shares | 32 | 30 |
| alpha flag | 28 | 30 |
None adds hits on both seasons, so none is adopted.
