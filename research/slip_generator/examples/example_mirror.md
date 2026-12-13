<details open>
<summary><b>Correlated Leg Rules</b></summary>

# Correlated Leg Rules

Reference panel, always shown with Slip Generator output (shadow / research only). Single source of truth for `rules_panel.py`.

## Rules

1. Build around one game script — not a list of players you like.
2. Stay at 2–3 legs for SGPs. Beyond 3 the margin compounds faster than any correlation benefit.
3. Price every leg straight first. If you wouldn’t bet the leg alone, don’t add it.
4. Check the correlation tax. Multiply the straight prices and compare to the SGP price. If the SGP pays less than ~70% of the independent price, the correlation discount is steep.
5. Avoid negative pairs unless you have a specific reason the book is wrong about the script.

## Strongest positive NFL pairs

- QB + WR1
- QB TDs + WR1 TD
- favorite + RB1 rushing
- high total + QB pass yards — *Reference only — passing-yards legs stay off NFL slips (standing rule); the generator excludes them.*

## Common traps

- team Under + star Over
- opposing RBs both Over
- RB1 rush over + his own team's pass volume over (etc.)
- QB pass yards over + own RB1 rush yards over (etc.; QB passing-yards legs are banned on slips anyway)
- RB1 rush over + game total under (etc.)
- same-player stacks such as WR1 receiving yards + WR1 receptions (etc.; one bet priced twice)

## Study evidence (reference only)

Source: `research/sgp_correlation/data/empirical_pairs.json` (SGP correlation study, research/sgp-correlation-20261211@c15f8c2e; see also `research/sgp_correlation/REPORT.md`). Lift = joint hit rate ÷ independent product; 1.00 = independent. These figures do not change any generator number or exclusion.

| pair | lift [95% CI] | n team-games |
|---|---|---|
| QB1 pass yds x R1 rec yds | 1.315 [1.277, 1.357] | 3,059 |
| QB1 2+ pass TD x R1 anytime TD | 1.501 [1.45, 1.56] | 3,059 |
| RB1 rush yds x team win, team favored 3+ | 1.117 [1.082, 1.153] | 1,362 |
| QB1 pass yds x game total over | 1.235 [1.2, 1.272] | 3,249 |
| R1 rec yds x game total under | 0.876 [0.84, 0.911] | 3,573 |
| RB1 rush yds x opp RB1 rush yds | 0.909 [0.851, 0.963] | 3,110 |
| RB1 rush yds x team pass attempts | 0.793 [0.757, 0.827] | 3,448 |
| QB1 pass yds x RB1 rush yds | 0.912 [0.873, 0.95] | 2,957 |
| RB1 rush yds x game total under | 0.956 [0.922, 0.989] | 3,451 |
| R1 rec yds x R1 receptions (same player) | 1.746 [1.694, 1.801] | 3,603 |

</details>

# Mirror slip with one flip: **PARTIAL HEDGE / VARIANCE REDUCER - NOT ARBITRAGE**

**SHADOW / RESEARCH ONLY - generator rules NOT adopted; projection_ready=false; no NFL cash until NFL-49 and NFL-56 pass; not a bet recommendation**

Condition: At most one slip can win, and only if ALL shared (non-flipped) legs hit. If any shared leg misses, BOTH slips lose. Slip A wins if the flip leg hits as originally written; slip B wins if it misses.

Push/void: book rules vary. A pushed/void SHARED leg is usually removed and both slips are re-priced at fewer legs (some books void a whole SGP). A pushed/void FLIP leg is usually removed from both slips, which then become the same shorter slip at two books: both can win or both lose. Check each book's rules.

**EXAMPLE DATA (fixture), not real**

Flip: Example WR A3 receiving_yards over 50.5 -> Example WR A3 receiving_yards under 50.5 (auto: lowest model p (or flip_candidate flag))

## slip_A at draftkings: decimal 8.0, stake 1.0, P(win) 0.22513

| leg | price |
|---|---|
| Example WR A1 receiving_yards over 50.5 | 100 |
| Example WR A2 receiving_yards over 50.5 | 100 |
| Example WR A3 receiving_yards over 50.5 | 100 |

## slip_B at fanduel: decimal 6.9579, stake 1.0, P(win) 0.17205

| leg | price |
|---|---|
| Example WR A1 receiving_yards over 50.5 | -110 |
| Example WR A2 receiving_yards over 50.5 | -110 |
| Example WR A3 receiving_yards under 50.5 | -110 |

## No-vig (every leg, incl. flipped side)

| leg | fair p | pinnacle fair | books |
|---|---|---|---|
| Example WR A1 receiving_yards over 50.5 | 0.5 | unknown | {'fanduel': -110, 'draftkings': 100, 'betmgm': -115} |
| Example WR A2 receiving_yards over 50.5 | 0.5 | unknown | {'fanduel': -110, 'draftkings': 100, 'betmgm': -115} |
| Example WR A3 receiving_yards over 50.5 | 0.5 | unknown | {'fanduel': -110, 'draftkings': 100, 'betmgm': -115} |
| Example WR A3 receiving_yards under 50.5 | 0.5 | unknown | {'fanduel': -110, 'draftkings': -120, 'betmgm': -105} |
Correlated Leg Rules check, slip A (reference only): correlation tax ratio unknown (no SGP price / straight prices supplied; payout is the product of best single-leg prices)
Correlated Leg Rules check, slip B (reference only): correlation tax ratio unknown (no SGP price / straight prices supplied; payout is the product of best single-leg prices)

P(shared all hit) 0.3972; P(A) 0.2251; P(B) 0.1720; P(both lose) 0.6028 (copula, 200000 draws)
Total stake 2.0 (1 unit each (no stakes or bankroll given)). Best case 6.0, worst case -2.0, EV 0.9985.

## Risk warnings
- RESEARCH ONLY: no NFL cash until NFL-49 and NFL-56 pass. Stakes below are hypothetical sizing for comparison.
- Full Kelly is extremely volatile: expect drawdowns of 50%+ of bankroll even with a true edge.
- Kelly is very sensitive to model error: overstating p by a few points turns a positive stake into a losing bet. Fractional Kelly (quarter or less) is the safer research default.
- Parlay payouts here are the product of best single-leg prices; books price SGPs lower, so real EV is lower.
- Hard stake cap applies after Kelly; correlation inputs are quarantined (not adopted) lessons.
