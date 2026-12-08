# Where our rung odds differ from FanDuel, best price, early vs late, and when lines open (2026-12-07)

Rico's question (12-07): FanDuel already knows what we know, so how do we agree with its line or beat it, and what
edges are we missing? This tests whether **our disagreement with FanDuel's ladder carries information**, plus three
cheaper ideas: shopping the best price, betting the early price, and knowing when lines open. It is research only:
no bet recommendations, no model or default changed.

## How it was tested

- **Rungs:** every FanDuel alt-over rung we saved before kickoff for receiving and rushing yards, weeks 8-13 2026:
  **11,546 rungs, 68 games** (wk8-9 Odds API ~90 min pre-kick, wk10-12 FanDuel public JSON ~2-3 h pre-kick, wk13 last
  pull before kickoff). FanDuel's price is taken as what you pay (1 / decimal odds, vig included).
- **Our chance:** the engine blend (sim_v7 Monte Carlo + spatial), walk-forward rows only. Week 13 uses the engine feed
  built 12-05, the day before the games, and nothing was fitted on week 13: it is fully forward.
- The raw engines run 7-9 points **below** the price on average (a constant bias, not disagreement), so the main table
  uses the engine **re-calibrated on earlier weeks only** (wk10-12 uses wk8-9; wk13 uses wk8-12).
- **Confidence ranges resample whole games**, because the 10+ rungs of one player's ladder rise and fall together.
  Naive per-rung ranges would be far too narrow.
- Gap buckets were fixed before looking at results.

## 1. Does our disagreement carry information? Yes, a little, and mostly on one side

Weeks 10-13, re-calibrated engine, out of sample (6,860 rungs, 39 games):

| we vs FanDuel | rungs | player-games | FD implied | we said | hit | hit minus FD (95% range) | ROI at FD price (95% range) |
|---|---|---|---|---|---|---|---|
| we lower 20+ pts | 346 | 89 | 67% | 38% | 62% | -5 (-14 to +3) | -7% (-22 to +7) |
| we lower 10-20 | 970 | 239 | 60% | 47% | 51% | **-9 (-14 to -5)** | **-19% (-28 to -10)** |
| we lower 5-10 | 1,275 | 361 | 44% | 37% | 41% | **-3 (-6 to 0)** | **-18% (-28 to -9)** |
| within 5 | 2,821 | 538 | 36% | 35% | 35% | -1 (-3 to +3) | -1% (-13 to +11) |
| we higher 5-10 | 681 | 228 | 37% | 44% | 41% | +4 (-1 to +9) | +9% (-10 to +27) |
| we higher 10-20 | 554 | 152 | 37% | 51% | 38% | +1 (-7 to +7) | +8% (-19 to +32) |
| we higher 20+ | 213 | 55 | 31% | 59% | 34% | +3 (-7 to +15) | +11% (-28 to +63) |

- Information test (logistic: result ~ FanDuel price + our disagreement): weight on our disagreement **0.25 (95% range
  0.04 to 0.45)** for weeks 10-13 re-calibrated, 0.18 (0.09 to 0.28) for raw engines over all weeks. Zero would mean no
  information; 1 would mean trust us fully. So our view is worth about **one fifth** of the way from FanDuel's number to
  ours. Both engines (sim and spatial) show it separately.
- **When we are lower, FanDuel's overs hit 3-9 points less than the price implies** and lose 18-19% (ranges exclude
  zero for the 5-20 point buckets). This is the useful half: a veto. It agrees with the parlay-reads FADE finding.
- **When we are higher, the overs hit only 1-4 points above the price**, not the 7-28 points we claimed. ROI is positive
  (+8 to +11%) but every range includes zero. We cannot say "step up" pays yet.
- Week 13 alone (12 games, fully forward) points the same way (we higher 5-10: 48% vs 38% implied) but 12 games is far
  too few to confirm anything.
- Log loss, week 13 forward (2,464 rungs): FanDuel price 0.558 vs FanDuel + engine 0.562 vs engine alone 0.568. **The
  price on its own was still the best single forecast.** Adding our view did not beat it in one week.
- **By market:** receiving: we lower 5+ -> -5 pts (-10 to 0), ROI -19%; we higher 5+ -> +3 pts, ROI +8% (range includes
  0). Rushing: we lower -> -7 pts (-12 to 0); we higher -> +3 pts, ROI +11% (range includes 0). Same shape.
- **By rung** (`rung_direction.csv`): the veto is strongest on step-downs (line-10: -10 pts, line-5 rushing: -13 pts)
  and on far long shots (rec line+30 when we are lower: 7% hit vs 14% implied, ROI -55%). Each rung bucket has 50-350
  rungs, so single rungs are thin.
- **By player:** 107 players with 3+ games. A player's average gap does not line up with how he did against FanDuel
  (correlation -0.04). There is no "the model is always right about player X". Per-player samples (3-5 games) cannot
  show it either way.
- **Two-sided main lines, week 13** (rec yds, rush yds, receptions; 628 props, 12 games): picking the side we favor hit
  43-54%, no better than the no-vig price. Too thin to judge.
- **Anytime TD / 2+ TDs** (week 13 only, 223 / 212 players, Poisson TD model fit on 2024-25): FanDuel's TD prices beat
  our model on log loss (0.503 vs 0.517). "We higher 10+" on anytime TD went 0 of 16. Too thin; no signal.

**Plain answer to "how is FanDuel so accurate?"** Its number already blends the same public information we use (usage,
matchups, injuries) plus what we do not have: sharp bettors' money, which moves its line, and copying of sharp books
(Pinnacle). Our engines add a real but small amount on top (about one fifth of the gap), mostly in telling us **which
overs to avoid**. That is consistent with every earlier study in this project.

## 2. Best price across books (2026 wk3-13, each book's last pre-kick pull, two-sided main lines)

Betting every prop at the best book instead of FanDuel (only when the other book is clearly better: same number at a
better price, or a better number at most 2.5 implied points dearer):

| market | side | props | games | another book better | gain per bet (95% range) |
|---|---|---|---|---|---|
| rec yds | over | 1,566 | 134 | 71% | **+3.0 pts (+1.7 to +4.4)** |
| rec yds | under | 1,566 | 134 | 86% | **+4.2 (+2.9 to +5.5)** |
| receptions | over | 1,057 | 87 | 75% | **+3.9 (+3.0 to +5.3)** |
| receptions | under | 1,057 | 87 | 81% | **+3.6 (+3.1 to +4.4)** |
| rush yds | over | 759 | 134 | 66% | **+3.7 (+1.7 to +5.7)** |
| rush yds | under | 759 | 134 | 82% | **+3.4 (+1.8 to +5.0)** |

Alt ladders, FanDuel vs DraftKings at the same rung (6,721 rungs, 32 games): DraftKings paid more on 57% of rungs; taking
the better of the two improved ROI from -16.2% to -11.5% (**+4.7 pts, range +3.6 to +6.1**).

**This is the one edge here that is proven: shopping adds 3-5 points of return on every bet, in every market.** It
does not make a losing read a winning one by itself (rung overs still lose ~11% at the best of two), but it is free
money on any bet we place. It needs accounts at more than one book.

Pinnacle vs FanDuel at the same main line (1,135 props, 70 games): Pinnacle's no-vig chance is a hair more accurate
(log loss 0.6906 vs 0.6913). When Pinnacle and FanDuel disagree by 4-7 points, the Pinnacle side hit 53% at FanDuel's
price (+8% ROI, n=38, range includes zero). Too thin, but it is the classic "soft book lags the sharp book" spot.

## 3. Early price vs the last price before kickoff (FanDuel, 2026)

Main lines (2,225 player-markets, 75 games, first save median **65 h** before kickoff, last save ~1 h before):
- **41%** of lines moved (median 2 yards); 13% moved 15%+ of the line.
- The late price was slightly more accurate than the early one (log loss 0.6871 vs 0.6882).
- **Hindsight only:** betting at the early number on the side the line later moved toward hit **54%** (n=718) vs
  **48%** at the late number. Being early is worth ~5-6 points **only if you can predict the move**. Our lean vs the
  Pinnacle open predicted the game-line move (r=0.37, n=58, market-scanner work), but nothing tested here predicts prop
  moves yet.
- Alt rungs (7,517, 44 games): betting every rung early or late made no difference (-8.3% both; difference range -1.4
  to +1.6). Rungs that later got cheaper (longer odds) had been overpriced early: hit 40% vs 47% implied at the open.
  Rungs that later shortened hit 43% vs 41% at open.

**Inactive / void risk of betting early (Rico's concern):** of props on FanDuel's board at the first save, **14%** were
off the board by the last pre-kick save, and **~10%** of players had no stat line (inactive, or active with zero
touches). About **2.3%** were both pulled and recorded nothing: those are the clear voids. FanDuel voids a player prop
if the player does not play, so a void returns the stake; the real cost of betting early is (a) money tied up, and (b)
a player who plays limited snaps after an injury, which is graded as a loss. We cannot separate (b) from normal misses
with this data.

## 4. When do lines open? (from the 92 saved pulls since 11-16; answer is only as sharp as the pull schedule)

Weeks 12-13, first pull that showed each market (the true posting time is between the pull before and this one):

| market | Sunday games | Thursday game |
|---|---|---|
| FanDuel game lines | ~12 days ahead (Tue of the week before) | same |
| Pinnacle game lines | Sunday evening, ~7 days ahead | Sun/Mon before |
| DraftKings / BetMGM game lines | seen Tue (we only pulled the current week until now) | same |
| FanDuel player props + alt ladders | **Mon evening to early Tue** for the first games (~5.5 days ahead); most games by Wed-Thu (median ~91-103 h before kickoff) | **Sunday night** (~93 h before) |
| DraftKings props (via StartWho) | Tue-Wed | Mon night/Tue |
| Pinnacle props | Wed (~76-94 h before) | Mon-Wed |
| BetMGM props (via StartWho) | Tue night-Thu | Tue-Wed |

**Week 14 right now (pulled Mon 12-07 ~11 AM ET, saved in `pregame/direct_lines/week14_open_watch/`):**
- Game lines for all 15 week-14 games from FanDuel, DraftKings, BetMGM, Caesars, BetRivers, bet365 (via Action
  Network), plus Action Network's opening line, and Pinnacle for 13 of 15 (no Pinnacle yet for HOU@WAS, NYG@SEA).
- Player props: **only Thursday MIN@NE is up**, on FanDuel (116 main-prop prices, 175 alt-ladder rungs, 54 TD prices;
  first seen Sunday 11:28 PM ET). No Sunday props on any book yet. Pinnacle has no week-14 props yet.

**What each book gives us from this server:** FanDuel: everything (game lines, props, alt ladders, TDs). Pinnacle: game
lines and main props (no TDs, no alt ladders). DraftKings and Caesars: blocked (403) directly; DraftKings, BetMGM,
Caesars, BetRivers, bet365 **game lines** come through Action Network, and their **main props** through StartWho (current
week only, so they appear once that week's slate is current). BetMGM direct: blocked (403). Action Network's props feed
answers but is empty without a login. **Not available: DraftKings/BetMGM alt ladders and TD prices.**

## Capture changes (this PR)

- `pregame/sportsbooks.py` (the newer PR 214 version: TD, 2+ TD, passing, combined yards) plus: Action Network now also
  pulls **next week's** slate, so DraftKings/BetMGM/FanDuel game lines and Action Network's opening line are saved from
  the day they post; and an append-only **`pregame/direct_lines/first_seen.csv`** records the first pull that saw each
  game/book/market (seeded with week 14 from git history and today's pull).
- `nfl-direct-lines.yml`: a pull every 3 hours Monday-Saturday (on top of the existing game-day schedule and PR 214's
  near-kickoff pulls), so opening times are known to within ~3 h; push trigger limited to main; timeout 20 min (the
  FanDuel tabs take ~7 min).
- Schedules only run from main, so this starts after the PR merges. Until then lines can be locked by running
  `python -m pregame.sportsbooks --out-subdir week14_open_watch/<stamp>` (what was done today).

## What this means for Rico's goal (hit rate and slips)

1. Use our disagreement as a **veto**: skip overs where we are 5+ points under FanDuel. That is proven on held-out weeks.
2. Do not treat "we are higher" as a step-up signal yet; it is +1 to +4 points, not significant.
3. **Shop every leg** across at least FanDuel and DraftKings: +3 to +5 points per bet, proven in every market.
4. Early lines only pay if we can predict the move; collect open-to-close history (now automated) and test our
   open-time projections against the moves for 4-6 weeks before acting on it.

## Files and how to re-run

Inputs: `quotes_props.csv.gz` from the odds-history branch (`claude/project-thread-4huwmz`), 2025 pbp and week-13 ESPN
logs from main, parlay-reads `legs_scored.csv` and the week-13 engine feed in `/mnt/project-files/parlay-reads-2026-12-05/`.
Build the player table with `research/breakout_triggers_2026-12-07/build.py` (PR 223 branch), then:

    python research/rung_disagreement_2026-12-07/build_rungs.py     # rungs.csv, main_w13.csv
    python research/rung_disagreement_2026-12-07/analyze.py         # gap buckets, information test (~4 min)
    python research/rung_disagreement_2026-12-07/shop_and_timing.py # best price, Pinnacle vs FD, open vs close
    python research/rung_disagreement_2026-12-07/td_gap.py          # anytime / 2+ TD
    python research/rung_disagreement_2026-12-07/open_timing.py     # first-seen times from git history (needs full history)

Outputs in `out/`.
