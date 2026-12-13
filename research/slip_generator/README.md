**[Correlated Leg Rules](CORRELATED_LEG_RULES.md)**: reference panel, always shown at the top of every markdown report (collapsible, open) and terminal output; print it with the --rules flag of either CLI.

# research/slip_generator: Sportsbook Slip Generator (SHADOW, refs NFL-106)

**SHADOW / RESEARCH ONLY.** Generator rules are NOT adopted. `projection_ready` stays false. No NFL cash until NFL-49
and NFL-56 pass. Free odds only: reads `pregame/direct_lines/*.json` (already committed by the existing cron). No paid
Odds API call, no new books, REQUIRED_BOOKS untouched. Outputs are guarded to `research/slip_generator/`.

| file | what |
|---|---|
| odds.py | American/decimal/implied; no-vig (multiplicative default, power, additive); EV; Wilson |
| board.py | Loads direct_lines; pairs two-way markets per book with no-vig fair odds for BOTH sides of EVERY market; best-price shopping; cross-book mismatches (line gap: spread/total/receptions 1.0, yards 5.0; no-vig gap 4 pts vs other books' median); pure arbitrage flags (implied sum < 100%, stake split per $100, stale/outlier suspicion when a leg's no-vig is 8+ pts off other books) |
| rules.py | Hard exclusions (passing yards; RB carry share < 50% or unknown; CUT; questionable/doubtful/out/model-suspect flags; MODEL-SUSPECT 12+ yd median-vs-line; 3-of-4 gate and current-QB filter must be explicitly true), weather flag-only, one-script-per-game check, safe alt / above-the-line only on a strong read, full/fractional Kelly + hard cap, risk warnings |
| correlation.py | Pair correlation from slip_construction-lane SGP lessons (walk-forward via learning.lessons_loader), lift -> latent rho -> Gaussian copula; negative pairs and same-player stacks excluded; unknown pairs independent + flagged |
| clv.py | CLV log (JSONL) and grading: price CLV and no-vig CLV; "unknown" (never zero) when no closing price; closing snapshot from git history of direct_lines |
| mirror.py | Mirror slip with one flip: PARTIAL HEDGE / VARIANCE REDUCER - NOT ARBITRAGE. Same slip at a second, different book with one leg flipped (manual or auto = lowest model p / flip_candidate flag); prices both slips, no-vig for every leg incl. the flipped side, copula P(A)/P(B)/P(both lose), best/worst/EV, Kelly or user stakes with total hard cap, push/void note, CLV logging of both slips; unavailable legs reported, never priced |
| rules_panel.py | Renders CORRELATED_LEG_RULES.md (single source of truth) as the markdown <details open> panel and the terminal box; reference-only per-slip annotations (SGP groups > 3 legs in one game, correlation tax ratio or unknown, known negative pairs) |
| generator.py | CLI: `--legs {4,5,6,8}`, market report, slips with independent vs correlation-adjusted hit rate, EV, Kelly stake, lesson context, pre-mortem |
| tests/ | pytest (fixtures are EXAMPLE DATA) |
| examples/ | example board/slate (EXAMPLE DATA) and example outputs |
| reports/ | real market reports from the free board |

## Run
    python -m research.slip_generator --week 15 --market-report
    python -m research.slip_generator --slate slate.json --week 15 --legs 6 --bankroll 500 --kelly quarter --max-stake-pct 0.01
    python -m research.slip_generator --slate slate.json --week 15 --legs 8 --alt-mode safe --log-clv research/slip_generator/clv_log/w15.jsonl
    python -m research.slip_generator.mirror --slip slip.json --week 15 --flip auto --bankroll 500 --kelly quarter --log-clv research/slip_generator/clv_log/w15.jsonl
    python -m research.slip_generator.clv --log research/slip_generator/clv_log/w15.jsonl --closing closing/2026_15_*.json
    python -m pytest -q research/slip_generator/tests tests/test_slip_lane_isolation.py

## Hit rate
`hit_rate_independent` = product of model leg p. `hit_rate_correlated` = Gaussian copula with credited lifts (lower CI95
if > 1, capped 1.6 per pair, slip lift capped 2x). Historical leg-count win rates from slip_construction lessons are
shown as context, not blended. Payout uses the best single-leg prices; books price SGPs lower, so real EV is lower.

## Data gap (blocker for a real Week 15 run)
As of the Dec 12 6:22 PM ET pull, Week 15 direct_lines hold game lines only (spread/total/moneyline, 5 bettable books).
Props for Week 15 are not posted yet, and a Week 15 projection slate (model p per leg + gates) does not exist yet.
