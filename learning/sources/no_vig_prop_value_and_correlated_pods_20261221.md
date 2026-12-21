# No-Vig Prop Value, Model Probability & Correlated Pod Construction (as of 2026-12-21)

**Source**: No-vig (de-vig) calculation methods for two-way player props, market efficiency research, SGP correlation studies, user strengths/failure lessons, and game-script/opportunity filtering. Research-only. projection_ready=false. Slip_construction lane only.

## Purpose
Teach the slip generator and learning models to:
1. Compute the no-vig (fair) probability from FanDuel / DraftKings (or multi-book) prop prices.
2. Compare that market fair probability against the model's projected probability for the same prop (conditioned on game script, opportunity, matchup, and recent role).
3. Identify when the model's read diverges enough from the soft-book price to justify a moderate leg.
4. Enforce strictly correlated 2–3 leg pods per game (max one primary leg per team + optional game-level alt spread/total or QB), with overall slip max of 7–8 legs and decent combined odds.

## No-Vig (De-Vig) Calculation for Props
For any two-way prop (over/under on the same number):
1. Convert each side's American odds to implied probability.
   - Negative odds: `abs(odds) / (abs(odds) + 100)`
   - Positive odds: `100 / (odds + 100)`
2. Sum the two implied probabilities. The excess over 100% is the book's hold/vig.
3. No-vig (fair) probability for a side = that side's implied probability / total implied probability (multiplicative method).
4. Report both the raw book price and the no-vig fair probability + fair American odds.

Example: FanDuel shows Over 55.5 receiving yards -115 / Under +105.
- Over implied ≈ 53.5%, Under ≈ 48.8%, total ≈ 102.3%.
- No-vig Over ≈ 52.3%, Under ≈ 47.7%.

Always compute no-vig from the best available price on the exact number across FanDuel, DraftKings, and any other connected books. Prefer the softest book only after shopping.

## Model vs Market Comparison
For every candidate moderate prop leg:
- Model projected probability (from game simulation + script/opportunity/matchup layers) vs no-vig market probability.
- Edge = model_prob − no_vig_market_prob.
- Only advance a leg when:
  - It clears the script/opportunity filter (opportunity, QB delivery under expected pressure, matchup, run/pass lean).
  - Edge is positive on the moderate number (not a stretch alt).
  - The number is in the user's green zone (moderate volume, not stretch).
- Flag when model and market agree closely (no edge) or when model is significantly higher/lower (potential alt-line or under opportunity).

The "real probability" the user sees is the model's script-conditioned probability, not the book's raw or even no-vig number. The no-vig number is the market's best estimate after removing vig; the model's number is the edge source.

## Correlated 2–3 Leg Pod Rules (per game)
Hard constraints:
- Maximum 2–3 legs per game.
- Prefer 1 primary player-prop leg per team + optional third leg that is game-level (alt spread, alt total, or QB volume) or a tightly correlated same-script complementary (e.g., lead-back moderate + same-team WR moderate when script supports both).
- All legs in a pod must share the same projected game script (pass-heavy, run-heavy, high total, etc.).
- Positive correlation preferred (QB volume + primary WR moderate, lead-back moderate + complementary, same-player yards + receptions).
- Negative or independent pairs are flagged or excluded.
- Overall slip maximum 7–8 legs across multiple games.
- Combined odds must be decent (avoid extreme juice or tiny payouts that cannot overcome variance). Prefer pods whose joint probability (after correlation adjustment) produces meaningful expected value after typical SGP hold.

## Integration with Existing Lessons
- Script/opportunity filter (failure lessons) is applied first.
- Strengths priority ranks surviving moderate pairs.
- Line shopping selects the best price on the exact moderate number.
- No-vig calculation is run on the shopped price.
- Model probability is compared to no-vig probability to confirm edge.
- Pod assembler enforces the 2–3 leg correlated constraint and overall leg cap.

## Status
shadow_eligible for slip_construction lane. Do not touch projection weights or sim inputs. Next build_lessons_store run should load this as a high-priority source alongside strengths, failure-avoidance, and market-efficiency files.

Refs: no-vig methods (multiplicative for two-way props), market_efficiency_takeaways_and_line_shopping_20261221.md, user_strengths_build_priority_20261221.md, user_slip_failure_lessons_game_script_20261221.md, SGP correlation studies.
