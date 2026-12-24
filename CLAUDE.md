# NFL Betting Model — Upgrade Brief

For any full NFL game breakdown, read `pregame/ANALYST_PROMPT.md` from current `main` of `GhostPapii21/nfl-matchup-database`. Follow its Output section, the master execution safeguards, and the exact game's coverage map and rushing intelligence board. Resolve main once per run and cite that revision. If the repository or either board is inaccessible, identify the missing source and mark the report incomplete.

## Your role
You are upgrading the existing NFL betting model in this folder into a
market-aware, self-evaluating system. Before writing any new code, audit
what already exists (data sources, models, backtests, outputs) and write a
short summary in AUDIT.md: what works, what's missing, what's broken or
leaking future data. Build on the existing code wherever possible.

## Core philosophy (follow this above everything else)
1. We are not predicting games. We are finding MISPRICED LINES. A bet is
   only good if our probability beats the price offered, after vig.
2. The closing line at sharp books (Pinnacle, Circa, or exchanges) is the
   best available estimate of true probability. Our main job is to beat it.
3. Wins and losses are noise over small samples. Closing Line Value (CLV)
   and probability accuracy are the signal.
4. No idea, feature, or "insight" from books or papers is trusted until it
   proves itself out of sample on our data.

## Required math (implement as tested utility functions)
- American odds -> implied probability:
  negative: |odds| / (|odds| + 100); positive: 100 / (odds + 100)
- De-vig: multiplicative method (normalize implied probs to sum to 1),
  plus power and Shin methods for comparison.
- Expected value per $1: EV = p * (decimal_odds - 1) - (1 - p)
- Kelly fraction: f = (b*p - q) / b. Default to 0.25 Kelly with a max
  stake cap (e.g. 2% of bankroll per bet). Never full Kelly.
- CLV: compare our bet price to the de-vigged sharp closing price, in
  both implied-probability points and percent.
- NFL spread/total conversion must account for key numbers. Build a
  push/margin distribution from historical results (3, 7, 10, 14, 6, 4
  for sides; 41, 43, 44, 47, 51 area for totals) instead of assuming a
  smooth normal distribution. Use it to price half-point moves and
  alternate lines.

## Strategy modules (build in this order)
1. Market scanner: pull odds from multiple books, de-vig the sharp book,
   flag soft-book prices with EV above a threshold (start at +2%).
2. Line movement tracker: store every timestamped odds snapshot from open
   to close. Detect steam moves, reverse line movement, and stale lines.
3. Prediction model: team power ratings plus features (QB status and
   quality, injuries, rest/travel, weather for totals, pace, EPA-based
   efficiency, market-implied ratings). Output probabilities, not picks.
   Bet only when the model and market disagree beyond a threshold that's
   been validated in backtests.
4. Niche markets: player props and alternate lines, priced with the same
   framework. Track these separately; they have different edges and limits.
5. Teasers: evaluate 6-point teasers crossing 3 and 7 (favorites -7.5 to
   -8.5, underdogs +1.5 to +2.5) using our own key-number distribution and
   current teaser prices. Books have adjusted prices, so verify the edge
   with data rather than assuming it.

## Evaluation (every model and strategy is scored on these)
- Average CLV and % of bets beating the close (primary metric)
- Log loss and Brier score vs. the de-vigged closing line (we only have an
  edge if we beat the market's own score)
- Calibration plot: predicted vs. actual win rate in probability buckets
- ROI with 95% confidence interval; report sample size every time and
  state plainly when it's too small to conclude anything (under ~1,000
  bets, results alone prove very little)
- Max drawdown and bankroll path under fractional Kelly
- All backtests are walk-forward: train only on data available before each
  game's kickoff. Explicitly check for and prevent leakage (closing lines,
  final injury reports, or results used before they'd have been known).

## Self-improvement loop
- Champion/challenger: the current production model is the champion. Any
  retrained or new model is a challenger and replaces the champion ONLY if
  it beats it on out-of-sample CLV and log loss over a meaningful sample.
- Retrain on a schedule (weekly in season). Log every model version, its
  features, training window, and scores in MODEL_LOG.md.
- Drift detection: track rolling 4-week and season-to-date CLV and log
  loss. If CLV turns negative or log loss falls behind the market, flag the
  affected strategy for review and reduce its stake size automatically.
- Research ingestion: when given a book, paper, or article, extract
  testable hypotheses into HYPOTHESES.md (one line each: idea, how to test,
  expected effect). Test them in backtests. Record results, including
  failures. Only proven ideas move into the model.

## Full game breakdowns
When asked for a full breakdown of any game, follow MASTER_PROMPT.md. The coverage map
(`engines/coverage_map/`) is a required part of it: read it for both defenses before kickoff, and
use the finished-game map with Next Gen Stats and charting when reviewing a game that was played.

## Guardrails
- The system recommends bets; it never places real-money bets on its own.
  Output a daily bet card (game, market, book, price, our probability, EV,
  suggested stake, reasoning) for human approval.
- Follow each data source's terms of service and rate limits. Prefer
  official APIs or licensed odds feeds.
- Never overwrite raw data. Keep raw, cleaned, and feature data separate.
- If something can't be validated, say so instead of guessing.

## Deliverables (in order)
1. AUDIT.md of the existing folder
2. Odds/probability utility module with unit tests
3. Historical odds + results dataset with timestamped line history
4. Market scanner and CLV tracker
5. Walk-forward backtest harness with all evaluation metrics
6. Prediction model v1, scored against the closing line
7. Champion/challenger retraining pipeline, MODEL_LOG.md, HYPOTHESES.md
8. Weekly report: bets, CLV, ROI with confidence intervals, drift flags,
   and what changed in the model

Work through these one at a time. After each deliverable, summarize what
you built, what the numbers show, and what you recommend next.

## 2-Legs-Per-Game Correlated Slip Architecture (Research Only)
- See `slips/RULES.md` for the full constraint spec (`projection_ready = false`, research/shadow only).
- **Hard structure**: All multi-leg slips are built from intra-game 2-leg pods (`5-leg = 2+2+1`, `6-leg = 2+2+2`, `7-8 leg = 3 pods + game spread/ML/total ONLY`, never a 3rd player prop in the same game).
- **Two-layer Python math**: Layer 1 `slips/pod_pricer.py` (bivariate intra-game simulation reusing `slips/joint.py` and `betmath/`; reports joint P(A ∩ B) alongside independent comparison, correlation boost, correlation tax, and EV) and Layer 2 `slips/slip_assembler.py` (cross-game portfolio optimizer multiplying distinct-game pod super-legs).
- **Approved books only**: FanDuel, DraftKings, Pinnacle, BetMGM (no Kalshi/prediction markets; zero paid Odds API calls).
- **Future model routing (math stays in Python)**: Opus 5.5 for heavy modeling, Sonnet 5.5 for assembly, Haiku 5.5 for high-volume parsing; LLMs handle judgment/edge cases only.
