# AUDIT: market-aware upgrade, starting point (2026-12-05)

Scope: what the repository already has for a market-aware, CLV-graded betting system, what is missing, and what is
broken or could leak future data. Written before any new strategy code. Research only: `projection_ready` stays
false, nothing places bets, no production default is changed by this audit.

## 0. One tension to settle first

The upgrade brief makes beating the sharp close (CLV) the main job. On 2026-12-05 Rico said the goal is the best
daily reads per game, breakout spots, and alt-line parlay slips, graded on how often they actually hit, and
explicitly not beating closing lines. These are compatible if both are scored, so the plan is:

- every bet, read and slip gets **both** grades: CLV vs the de-vigged Pinnacle close (where a close exists) and
  actual hit rate vs the break-even of the price taken;
- CLV is the faster, lower-noise signal for deciding whether a strategy is real; hit rate is what Rico sees on the
  card. A strategy that hits often but loses CLV is flagged, not promoted.

## 1. What exists and works

| Area | Where | State |
| --- | --- | --- |
| Game results + one pre-game line per game, 1999-2026 | `data/historical/nflverse/games.csv` | 7,548 games; spread, total, ML and juice present for every game 2010-2025 (2026 through about week 9). Enough for a key-number margin and total distribution (3,207 games 2015+). Single snapshot, not a named sharp close. |
| Timestamped multi-book quotes (main lines + props + alts) | `pregame/direct_lines/*.json`, saved by GitHub Actions; full history is the git history of that folder | FanDuel every run. **Pinnacle direct since 2026-11-19** (62 runs through 12-05; game lines, halves, quarters, rec/rush yds, receptions). Action Network multi-book game lines in 48 of those runs. DraftKings and Caesars fail with HTTP 403 in every run since 11-19. |
| Odds API line history | `pregame/line_history/*.jsonl` | Week 10 only (14 games, 149 snapshots, DK/FD/Pinnacle). Not continued. |
| Price freezes before kickoff | `pregame/price_freezes/` | 43 game freezes (Week 10 onward). |
| FanDuel alt ladders | git history of `pregame/direct_lines` (extracted in PR #209) | Weeks 8-12, 56 games, 9,082 rungs, about 3 h before kickoff. |
| Odds math | `pregame/odds.py`, `calibration/clv_tracking.py`, `grading/core.py`, `engines/sim_v7/market_clv.py`, `research/edge_2026/fair_price.py`, `market_calibration/push_probability.py` | Each has its own implied/de-vig (multiplicative only). No power or Shin, no Kelly anywhere, no shared tests. |
| Push-aware pricing | `market_calibration/push_probability.py` | Push-aware probabilities and EV for integer lines; Poisson / negative binomial pmfs. Good, reusable. |
| Game-market pricing that keeps key numbers | `dashboard/gamemodel.py` + `dashboard/game_history.csv` | K=250 nearest real games 2022-2026 by implied team points; prices full game, halves, quarters by counting. |
| CLV grading | `grading/core.py` (`closing_quote`, `clv`), `engines/sim_v7/market_clv.py` | Same-book close, fail-closed when no later snapshot exists. Not graded against a sharp book. |
| Player engines | `engines/sim_v7`, `engines/spatial`, `engines/dooe`, `engines/board_feed.py` | On main. sim_v7 + spatial feed the research reads (PR #209); the live board is still `dashboard/opportunity.py`. |
| Research backtests (12-05) | PR #208 edge vs market, #209 parlay reads (merged), #210 prop theories, #211 archetype matchup, #212 RB audit | See section 4 for what they found. |
| Walk-forward discipline | `evaluation/` pristine protocol, dev/eval splits in DOOE, spatial, PR #208 to #212 | Present in the recent research. Not enforced by a shared harness. |

## 2. What is missing (against the brief)

1. **A sharp-close history for CLV.** Pinnacle has been saved only since 2026-11-19 (about 2.5 weeks, wk12-14).
   Before that there is no named sharp close; nflverse's line is one unnamed snapshot.
2. **More than one soft book.** DraftKings and Caesars direct pulls are blocked (403). FanDuel is the only soft
   book with props; Action Network gives other books' game lines only. A scanner with one soft book is thin.
3. **A historical odds dataset with open-to-close paths before week 10.** The 265k week 3-9 quote bodies noted in
   `data/historical/MANIFEST.md` are hash-only (not in the repo). The Odds API historical endpoint needs the real
   key, which exists only as a GitHub Actions secret (the cloud env has a 3-character placeholder; the host
   answers 401). Action Network answers 403 from this cloud env.
4. **Shared, tested odds/EV/Kelly/CLV utilities.** Built in this PR as `betmath/` (deliverable 2).
5. **Key-number margin and total distributions for alt lines, half points and teasers.** Built in `betmath/keynumbers.py`.
6. **Steam / reverse-line-movement / stale-line detection.** None. Snapshot cadence (Actions schedule, irregular,
   hours apart) is too coarse for steam; stale-line checks vs Pinnacle are feasible.
7. **A game-level prediction model scored vs the close** (power ratings, QB, rest, weather, EPA). Not present;
   `gamemodel.py` is market-implied, not a rating model.
8. **Shared walk-forward harness** with log loss / Brier vs the de-vigged close, calibration buckets, ROI with CI,
   max drawdown, Kelly bankroll path. Each research folder computes its own subset.
9. **Champion/challenger registry, MODEL_LOG.md, HYPOTHESES.md, drift flags, weekly report.** None.
10. **A daily bet card for approval.** The Sunday reads (PR #209) are close; no stake column, no EV vs best price.

## 3. Broken, risky, or leaking (verify before reuse)

| # | Issue | Risk | Where |
| --- | --- | --- | --- |
| L1 | nflverse `spread_line`/`total_line`/moneylines are a pre-game snapshot close to the close. Using them as the **entry price** of a backtest bet is look-ahead (you could not have bet the close at open). | High | any backtest pricing bets off `games.csv` |
| L2 | `dashboard/gamemodel.py` draws neighbours from `game_history.csv` 2022-2026, which can include the game being priced and later games. Fine live; **in-sample** if used in a backtest without a date cut. | High for backtests | `dashboard/gamemodel.py` |
| L3 | "Active-set workload" (RB audit, PR #212) and snap-based roles know who actually played. That is post-inactives information (T-90 min). Valid only if graded against prices available after inactives, not against early-week lines. | Medium | PR #212, any `snaps_*.parquet` feature |
| L4 | `inj26.parquet` and similar nflverse pulls are the season file as of the pull, carrying final report status. Without the report timestamp a backtest can use a Friday/Saturday status before it existed. | Medium | weather/injury backtests, packets |
| L5 | The "close" in `grading/core.closing_quote` is the last snapshot this repo saved, not the market close. With the Actions schedule it can be 1 to 6 hours before kickoff (week 12 Sunday's last Pinnacle snapshot was 12:35Z, about 5.5 h before 1 pm ET games). CLV measured to it is understated and noisy. | Medium | `grading/core.py`, PR #208 |
| L6 | Thresholds chosen in-sample: ceiling-lean cut (median<=70 & P(90+)>0.18), PR #208 leads (median gap>=15 etc.), several PR #210/#211 rules. They are hypotheses, not validated edges, until scored on later weeks. | Medium | `engines/spatial/edges.py`, PR #208, #210, #211 |
| L7 | The parlay-read backtest prices FanDuel ladders about 3 h before kickoff, so it measures hit rate vs price, not CLV. That is consistent with Rico's goal but cannot be compared with early-week CLV numbers. | Low | PR #209 |
| B1 | Odds math copied in six modules with small differences (rounding, same-book vs cross-book de-vig). Results can disagree across reports. | Low | section 1 list |
| B2 | `evaluation/tests/test_readiness.py::test_evidence_boundary_derived_live_from_repo` hard-codes an empty week 12 lock list and fails since week 12 locks were committed (stale test, seen 2026-11-29). | Low | `evaluation/tests/` |
| B3 | sim_v7 RB carry-share bug candidate (memory note, not confirmed). | Unknown | `engines/sim_v7` |

## 4. What the numbers already say (do not redo)

- FanDuel closing receiving lines beat our model on targets/receptions (MAE 1.44 vs 1.55); model-market
  disagreement slope about 0 at close (PR #208).
- Early-week lines: the volume-first model shows positive CLV (+1.3 to +1.5 prob points at 8-point edges, CI > 0)
  but below the hold, so not yet a profitable bet (PR #208).
- FanDuel overprices every alt-over rung by 3 to 7 points; STEP UP reads beat price only on small lines
  (backup RBs, TE2, QB rush); FADE overs lose 8 to 17% (PR #209).
- Season average vs line: no edge; median a weak tilt; QB change is a veto (PR #210).
- Samples are small everywhere: 834 FanDuel main lines (weeks 10-12), 56 games of ladders. A 3-point edge needs
  roughly 750 bets per strategy to show up at 95%.

## 5. Key-number check from the new utilities (2015-2025, 3,207 games)

- Share of games decided by exactly 3: 14.8%; by 7: 8.7%; by 10: 4.8%; by 6: 6.9%; by 14: 5.2%; by 4: 4.6%.
- For a 3-point favourite, 9.7% of games land exactly on 3 (walk-forward 2016-2025, n=390; the default model says
  7.9%, a smooth normal says 3.0%). Buying -3 to -2.5 is worth about 4.1 points of no-push win probability;
  -2.5 to -2 is worth 1.4.
- Walk-forward 2016-2025 (2,761 games, `research/keynumber_walkforward_2026-12-05/`): the default key-number
  model beats a smooth normal on exact-margin log loss in 10 of 10 seasons (3.838 vs 3.964) and on win/push/lose
  for sides (0.7656 vs 0.7735); on totals it ties the normal for over/push/under (0.7309 both). It
  under-estimates teaser legs by 4 to 6 points, so teasers will be scored on raw counts until that is fixed.
- Wong-style 6-point teaser legs, raw 2015-2025 counts: favourites of 7.5 to 8.5 cover the teased line 73.4%
  (n=256; 75.0% 2015-19, 72.2% 2020-25); underdogs of 1.5 to 2.5 cover 77.3% (n=493). A 2-team teaser at -120
  needs 73.9% per leg. So favourite legs are at or below break-even since 2020 and dog legs are a few points above,
  before any walk-forward test with real teaser prices. Not validated yet.

## 6. Data reachable from this cloud environment (checked 2026-12-05)

| Host | Result |
| --- | --- |
| Pinnacle guest API | 200 (reachable; saved snapshots already come from Actions) |
| ESPN site API | 200 |
| DraftKings sportsbook site | 200 for the home page; the direct odds pull still fails 403 in Actions |
| the-odds-api.com | 401 (reachable, placeholder key; real key only in GitHub Actions secrets) |
| Action Network API | 403 here (works from Actions) |
| github.com nflverse releases | 403 here (games.csv already in the repo) |

Practical route to a historical dataset (deliverable 3): rebuild line paths from the git history of
`pregame/direct_lines` (FanDuel + Pinnacle + Action Network, weeks 10-14 now, growing every run), plus nflverse
results and closing-ish lines for 1999-2026. Backfilling earlier weeks needs either the Odds API historical endpoint
run inside GitHub Actions (costs credits; needs Rico's OK) or a licensed feed. Adding a tighter pre-kickoff
Pinnacle snapshot (T-10 min) would fix L5 going forward.

## 7. Recommended order from here

1. `betmath/` (this PR): one tested home for the math; later PRs migrate the six copies to it.
2. Deliverable 3: line-history builder from git history into `data/odds_history/raw` (untouched) ->
   `clean` (one row per book/market/selection/timestamp) -> features. Never overwrite raw.
3. Deliverable 4: scanner (Pinnacle de-vig vs FanDuel and Action Network books, +2% EV flag) and CLV tracker that
   grades every read and slip both ways (CLV + hit rate).
4. Deliverable 5: one walk-forward harness that the existing research folders can call.

## 8. Progress log

- 2026-12-06: `betmath.blend_log_odds` added with tests; default weight 0 (market only) until HYPOTHESES.md H1
  passes a walk-forward test.
- 2026-12-06: deliverable 3 built as `data/odds_history/game_lines/` (raw sources are read in place, not copied or
  changed). 129 games in weeks 6-14, 100k pre-kickoff quotes, 84 games with a Pinnacle close. L5 confirmed: only 8
  of those 84 Pinnacle closes were saved within 60 minutes of kickoff. Weeks 1-5 have no timestamped named-book quotes.
