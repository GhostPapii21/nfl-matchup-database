# Post-game learning loop: first walk-forward run (2026-12-06)

Code: `postgame_review/` (design and commands in its README). Master prompt for
any AI: `MASTER_PROMPT.md` at the repo root. Research only.

Rows: 20,629 graded projections. Learner trained walk-forward from 2025 wk10;
everything below is scored on **2026 wk4-12** (129 games), weeks the learner
had not seen when it made each correction. 2026 wk1-3 have no saved engine
projections and are used only as history for features.

## 1. Did learning from past misses make projections better?

Mean absolute error, engine vs learned (95% bootstrap CI over games):

| market | n | engine MAE | learned MAE | gain | CI | verdict |
|---|---:|---:|---:|---:|---|---|
| receiving yards | 1,788 | 19.55 | 18.73 | +0.82 | +0.46 to +1.17 | better |
| receptions | 1,788 | 1.453 | 1.441 | +0.013 | -0.010 to +0.038 | not proven |
| rushing yards | 2,007 | 8.38 | 7.86 | +0.52 | +0.32 to +0.71 | better |
| passing yards | 219 | 63.4 | 64.3 | -0.93 | -4.2 to +2.7 | not proven (tiny n) |
| combined yards | 1,788 | 24.09 | 23.70 | +0.39 | +0.11 to +0.69 | better |
| anytime TD (Brier) | 2,007 | .1706 | .1692 | +.0015 | +.0001 to +.0028 | better, tiny |

Against the book (rows with a FanDuel line): the learned projection closes most
of the gap but **still does not beat FanDuel**.

| market | n | book MAE | learned MAE | book Brier | learned Brier | learned side hit |
|---|---:|---:|---:|---:|---:|---:|
| receiving yards | 1,298 | 20.43 | 20.59 | .2501 | .2515 | 49.9% |
| receptions | 947 | 1.518 | 1.498 | .2424 | .2459 | 56.4% (unders 53.5% base) |
| rushing yards | 630 | 18.10 | 18.92 | .2492 | .2988 | 51.9% |

Spread/total (129 games): engine ATS 45.6%, learned 51.2%; totals engine 45.0%,
learned 56.6%. Line MAE is still lower than both. Far too few games to conclude.

## 2. What it learned, and what held up

A lesson "held up" if taking it out made 2026 out-of-sample accuracy worse with
a CI that excludes zero (`lessons.csv`).

**Held up**
- **Trust the book's number.** In every yards/receptions market the loop learned
  to move the engine about 70-80% of the way toward the FanDuel line
  (coefficient on log(line/engine): rec yds 0.80, receptions 0.67, rush 0.75),
  same sign in every weekly refit. This is the biggest single gain (rec yds
  +0.42 MAE, rush +0.58). In plain words: when the book and our engine
  disagree, the book is usually closer, and the loop found that on its own.

**Consistent direction but not proven yet** (same sign in most refits, CI includes 0)
- QB change: about -16% passing yards in the first game after the starter changes.
- Wind 15+ mph: about -15% passing yards, -6% receiving yards, +7% rushing (rain and cold flip sign between refits).
- Teammates out: freed target/carry share lifts combined yards (+0.10 MAE gain, CI -0.03 to +0.23).
- Player bias (this player keeps beating/missing the engine): helps every yards market a little.
- Defense bias (other players beat the engine vs this defense): positive in every refit, small.

**Hurt** (taking them out improved accuracy)
- Route-zone fit vs the defense's leaky zones (receiving yards). Without 2026
  route data this is built from targeted-zone mix only; not good enough.
- Role trend for rushing; QB change for anytime TD (tiny).

## 3. Why players broke out or flopped (2026 wk4-12, `why_tables_2026.csv`)

Breakout = actual at or above the engine's 90th percentile; dud = at or below the 10th.

| market | breakouts | top reasons | duds | top reasons |
|---|---:|---|---:|---|
| receiving yards | 236 | defense collapsed 25%, one big play 22%, role up 14%, teammate out 9% | 248 | role down 20%, early exit 12%, defense held 12%, no visible reason 10% |
| receptions | 288 | role up 30%, teammate out 20%, team threw more 8% | 117 | role down 50%, early exit 13% |
| rushing yards | 304 | defense collapsed 22%, teammate out 17%, role up 12% | 55 | role down 40%, defense held 24%, early exit 13% |

Receptions are a volume story (role and absences); yards are an efficiency
story (defense collapse and single big plays), which is why yards breakouts are
hard to see coming before kickoff.

## 4. Take the line, step up, or pass (`decisions_2025_2026.csv.gz`)

Thresholds chosen on dev weeks (2025 wk10-18 + 2026 wk4-7), then frozen:
- TAKE OVER and TAKE UNDER at the main line: lost money on dev at every EV floor -> **switched off**.
- STEP DOWN: model said 97% and they hit 60% -> **switched off** (matches the 12-05 finding).
- **STEP UP** (alt rung above the line, EV >= 5%, model P >= 25%): dev 218 bets +9.5%.

Eval 2026 wk8-12 (never used to choose): **STEP UP 84/293 (28.7%) at a median +310, ROI +12.8% (CI -8% to +34%)**.
The model said 30.0% on average, so its rung probabilities were about right.
Without the learning layer the same rule went 47/192, +8.5%. Promising, **not
proven**: 293 bets is well under the ~1,000 that would mean something, and the
gain is uneven (rec yds lines 20-40 lost 42%; lines of 20 or less and 60+ did best).

Most step-ups come from the engine's wider upper tail vs FanDuel's alt pricing,
not from a median far above the line.

## 5. This week (week 13, before inactives)

`live_w13_pre_inactives/live_reads_2026_w13.md`: every FanDuel rec/receptions/rush
line with season avg, last 3, learned matchup, engine and learned median,
P(over), action and what moved the number. Example in Rico's format:
Chuba Hubbard rushing, book 68.5, season avg 93.5, last 3 136.7, engine 86,
learned 82, P(over 68.5) 62% -> STEP UP 109.5+ at +410 (model 29%).
44 step-ups fire on the slate; that is how often the rule fired in backtest
too, so treat them as a pool for small-stake longshots, not 44 bets. Re-run
with `--inactive` after inactives.

## 6. Data gaps (what would make this smarter)

- No book prices saved for passing yards, anytime TD or combined yards, so
  those markets are graded vs outcome only. Saving FanDuel passing yards, TD
  scorer and rush+rec prices each week is the cheapest fix.
- No routes run by untargeted players and no 2026 coverage-by-play data, so
  "this receiver's route tree vs where this defense leaks" can only use
  targeted zones (which hurt). Sharp Football route/coverage exports (Rico has
  them in ChatGPT) would be the first thing to test here.
- Engine projections exist only from 2026 week 4; weeks 1-3 can't be graded.
- Inactives are inferred from snaps; weather uses game-record weather. Live
  runs need the real inactive list and forecast.
- Small samples everywhere: 129 games, 219 QB games.

## 7. Hypotheses to test next (idea | test | expected)

- Sharp route participation (routes/dropback) as role feature | add as f_route_share, same walk-forward | improves receptions MAE
- Step-up only on lines <= 20 or >= 40 | pre-register, wait for wk13-16 | lifts step-up ROI
- QB change veto on overs in the decision layer | apply as hard rule, compare wk13-16 | fewer losing overs
- Rain from forecast (not game record) | pull forecasts at T-3h | same -13% pass yds
- Learn the blend weight per player tier (stars vs depth) | split market_gap by line bucket | better calibration on low lines
