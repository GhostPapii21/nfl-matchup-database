# Market Efficiency Takeaways & Softer-Prop Line Shopping (as of 2026-12-21)

**Source**: NFL market efficiency research (spreads/totals highly efficient; player props and alts softer), closing-line studies, prop price comparisons across books, and user settled-slip patterns. Research-only. projection_ready=false. Slip_construction lane only.

## Purpose
Train the slip generator and learning models on where the real edge lives and how to exploit FanDuel, DraftKings, and similar books being softer on player props than sharp books (Pinnacle, Circa, exchanges). Emphasize efficient line shopping on the moderate volume pairs that match the user's strengths.

## Key Practical Takeaways for the Model
1. **Main lines (spreads, totals, moneylines) are very efficient.** Closing spreads are nearly unbiased (~+0.09 point average error historically). Beating them consistently requires strong CLV and is not the primary target.
2. **Player props and alternate lines are softer.** Books set most props from season averages and smaller samples. They under-adjust for game script, opportunity, QB pressure/delivery, individual coverage, and role changes. Typical prop hold is 6–9% vs ~4.5–5% on spreads.
3. **Moderate volume pairs are the highest-density edge zone.** Primary WR 40–80 yards + QB, lead-back moderate + complementary, same-player moderate yards + receptions. These align with user strengths and sit where script/opportunity is least fully priced.
4. **Stretch alts and multi-TD stacks are the public side.** Higher effective hold, more shading against overs ("over tax"), and lower joint hit rates in user history.
5. **One script-mismatched leg kills multi-leg tickets.** Structurally good 7–8 leg slips failed when a "favorite player" leg did not match the actual opportunity and script. Every leg must clear the script/opportunity filter.
6. **CLV is still the best short-term skill signal**, but measure it against the specific book and number you bet. Be aware that prop overs carry an over tax; unders and moderate lines convert CLV more cleanly.
7. **Line shopping materially reduces hold on props.** Same-number comparisons across books can cut effective margin roughly in half. Receptions props show the largest gaps; moderate yardage props still show meaningful differences.

## Implications for Slip Construction
- Prioritize 2-leg (or clean 3-leg) same-script pods using the green-zone pairs from the strengths file.
- Apply the game-script and opportunity filter to every candidate leg before ranking.
- Prefer moderate numbers over stretch versions of the same player.
- Flag or exclude stretch alts, multi-TD stacks, and secondary stretch legs.
- In longer constructions, surface the weakest script-aligned leg and recommend replacement or a shorter pod.
- After selecting a moderate prop leg, shop the best available price on that exact number across FanDuel, DraftKings, BetMGM, and any other connected books. Prefer the softest book only when its price is best or competitive after shopping.
- Treat FanDuel/DraftKings prop lines as the soft reference to beat via shopping and script filtering, not as the sharp closing benchmark.

## Efficient Line-Shopping Rules
1. Always compare the same number (e.g., 50.5 receiving yards) across books before locking a leg.
2. Prioritize shopping on receptions props first (largest observed price gaps), then moderate yardage props.
3. Prefer the book that offers the best price on the moderate number that already cleared the script/opportunity gate.
4. When building SGPs, shop each leg independently where possible; note that SGP pricing is book-specific and may not fully reflect single-leg edges.
5. Track the price taken versus the closing price on the same book and number for CLV feedback.
6. Avoid forcing a leg onto a book solely because it is the user's primary app if a meaningfully better price exists elsewhere on the same moderate number.

## Status
shadow_eligible for slip_construction lane. Do not touch projection weights or sim inputs. Next build_lessons_store run should load this as a high-priority source alongside the strengths and failure-avoidance files.

Refs: market efficiency research (nflanalytic, odds-api, abstractsports, upside.tools), user_strengths_build_priority_20261221.md, user_slip_failure_lessons_game_script_20261221.md, sgp_correlation_heatmap_20261221.md.
