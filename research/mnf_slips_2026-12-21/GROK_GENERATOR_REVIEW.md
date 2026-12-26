# Review: Grok's slip generator (2026-12-21)

What was reviewed:
- **Code**: draft PR #357 (`research/correlated-2leg-pods-20261221`, commit 31101c14): `slips/pod_pricer.py` (pair rules + pod pricing), `slips/slip_assembler.py` (cross-game 2+2+1 / 2+2+2 builder). Not merged.
- **Learning docs** merged to main this morning (8b7b76be..8b4e8640): `learning/sources/sgp_correlation_heatmap_20261221.md`, `user_strengths_build_priority_20261221.md`, `user_slip_failure_lessons_game_script_20261221.md`, `market_efficiency_takeaways_and_line_shopping_20261221.md`, `no_vig_prop_value_and_correlated_pods_20261221.md`, plus the heatmap image Rico sent. No code reads these docs (grep finds no import or path reference), so they change nothing until something is wired to them.

Checked against: `learning/sources/empirical_pairs.json` (2,018 games, nflverse play-by-play 2018-2026, per-season lift and phi), `rico_slips/out/HISTORY.md` (Rico's 261 graded NFL legs, 43 tickets), and tonight's run.

## Verdict
Not everything we need. Keep its conflict filters and its "price the pod from sim trials" idea. Do not use its pair whitelist, its two bans, its heatmap numbers, or its 7-8 leg cap.

## 1. Correlation methods

| Pair | Grok heatmap | Our 2,018-game study (phi / lift) | Verdict |
|---|---|---|---|
| QB pass yds x his WR1 rec yds | 0.68 | 0.30 / 1.32 (every season above 1) | real, Grok 2x too high |
| Same player rec yds x receptions | 0.76 | 0.55 / 1.75 | strongest real pair, Grok roughly right |
| Lead back x TE/slot volume | 0.66 | RB1 rush x R1 rec yds -0.02 / 0.98 | **not correlated** |
| WR1 x WR2/slot | 0.48 | 0.01 / 1.01 | **not correlated** |
| RB1 rush yds x own team wins | not listed | 0.22 / 1.23 | real, missing from Grok |
| QB pass yds x own RB1 rush yds | not listed | -0.08 / 0.91 | negative (PR 357 rejects it, correct) |
| Stretch alts "weak" (0.28) | 0.22-0.35 | QB x WR1 at ceiling: lift 1.64 vs 1.32 at median | wrong direction: stretch legs miss more because each leg is less likely, not because they co-move less |
| Cross-game legs | 0.16-0.25 | 0 by construction | impossible; different games are independent |

The heatmap also labels its red cells "negative" while every number is positive, and its caption says "Historical NFL 2021-2024, Pearson" while the doc says it came from Rico's settled tickets. 43 tickets cannot fill a 9x9 matrix. The ordering is roughly right, the magnitudes are invented, and it mixes up "how often both legs hit" with "how much they move together".

**PR 357 code**
- Good: conflict filters (game-total under + player over, opposing RB overs, RB rush + own pass volume) match our study (lifts 0.88, 0.91, 0.79-0.91). Pricing pods from paired sim trials and printing the independent product next to it is the right method.
- Only 5 hand-coded pair types are allowed. Anything else is "unclassified, rho 0" and rejected, even when priced from sim trials. **Tonight it rejected 54 of 55 candidate pairs; only Walker rush + KC moneyline passed** (`pairs_generator_check.csv`).
- It bans QB passing yards and same-player yards + receptions. Those are the two strongest real pairs in our study, and they are #1 and #2 on Grok's own strengths list. The code and the docs contradict each other.
- Its rho values (0.24-0.44) are hand-set. Its own walk-forward shows the "zone beater" prior scoring worse than independence.
- It cannot build a single-game slip: the assembler needs pods from 3 different games. For tonight the whole slip had to be priced with `slips/joint.joint_from_hits` directly.
- Bugs: `_is_primary_receiver` returns True for any leg with a receiving market (an RB counts as a "primary receiver"); RB1 = whoever has the highest rush line; EV ranking with no minimum chance pushes backups and longshots to the top (its own report says so).
- No real SGP prices anywhere, so every EV it prints uses the product of straight prices. FanDuel's SGP price is shorter, so those EVs are too high.

**What correlation really looks like in one game.** Tonight's 4,000-trial sim agrees with the study: different players on the same or opposite team are close to independent (lift 0.96-1.03). Real correlation shows up in three places: the same player (lift 1.2-1.4 in the sim), a QB with his own receivers, and a lead back with his team winning. "Correlated to the game script" mostly means each leg is more likely under the script we expect. It does not mean the legs move together.

## 2. Grok's read of Rico's history

| Grok says | Our records | Holds? |
|---|---|---|
| Same-player moderate multi-stat is the top strength (~75-82%) | 18 of 23 same-player blocks all hit (yds + receptions 7/10). Many were built live, and live legs hit 26/29 | mostly; small sample |
| Moderate WR 40-80 is a strength | rec yds by rung: under 30 79% (15/19), 30-59 66%, 60-89 65%. Yardage is his best market every stretch (72%) | yardage yes; "40-80" is not special |
| Lead back 50-100 is a strength | rush+rec 60-89 11/12, rush 60-89 9/14 | yes |
| Strengths are edges | Against the price his legs hit 50% vs 51% needed (n=40) | **no**: safer rungs hit more because they cost more |
| Main loss = one script-mismatched "favorite" leg | 5 of 43 NFL tickets cashed. 5-7 legs 1/14, 8-10 legs 3/21, 11+ 0/6. With legs at 67-75%, an 8-leg slip should cash 4-10%, which is what happened | **no**: leg count is the leak; the favorite-leg story has no data behind it |
| (not mentioned) | TD legs: 6 of 11 losing legs on 12-06; 2+ TD 4/14; receptions 6+ 8/18 | Grok misses both |
| Max 7-8 legs per slip | the data says 7-8 legs is where his tickets die | keeps the leak |

## 3. Its improvement advice
- Script and opportunity filter on every leg: good, and we used it tonight. Example: yesterday's slip had Emmett Johnson 10+ rush yds. Walker is back (20 and 19 carries), Johnson had 1 carry in each of the last two games, so that leg is gone.
- Line shopping: good. Our 12-07 test found +3-5 points from best-price shopping.
- No-vig math: correct for two-way props. FanDuel alt ladders are one-sided, so it needs a rung-tax correction (we anchor each ladder to its two-way main line).
- Missing: a TD rule, a leg-count cap near 5-6, receptions 6+ only on step-up spots, and capturing FanDuel's real SGP price so correlation tax can be measured.

## 4. What to change before PR 357 is used
1. Add a single-game mode (5-6 legs, 2-3 per team).
2. Replace the whitelist + hand rho with pricing from sim trials, checked against `empirical_pairs.json` lifts. Reject only measured-negative pairs.
3. Lift the passing-yards and same-player bans, or limit them to one same-player stack per slip.
4. Add a minimum leg chance (about 55%) and real role detection (snap/target share, not the line).
5. Save FanDuel SGP prices when slips are built, so EV stops using the straight-price product.
