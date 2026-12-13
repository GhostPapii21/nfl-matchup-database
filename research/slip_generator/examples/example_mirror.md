# Mirror slip with one flip: **PARTIAL HEDGE / VARIANCE REDUCER - NOT ARBITRAGE**

**SHADOW / RESEARCH ONLY - generator rules NOT adopted; projection_ready=false; no NFL cash until NFL-49 and NFL-56 pass; not a bet recommendation**

Condition: At most one slip can win, and only if ALL shared (non-flipped) legs hit. If any shared leg misses, BOTH slips lose. Slip A wins if the flip leg hits as originally written; slip B wins if it misses.

Push/void: book rules vary. A pushed/void SHARED leg is usually removed and both slips are re-priced at fewer legs (some books void a whole SGP). A pushed/void FLIP leg is usually removed from both slips, which then become the same shorter slip at two books: both can win or both lose. Check each book's rules.

**EXAMPLE DATA (fixture), not real**

Flip: Example WR A3 receiving_yards over 50.5 -> Example WR A3 receiving_yards under 50.5 (auto: lowest model p (or flip_candidate flag))

## slip_A at draftkings: decimal 8.0, stake 7.76, P(win) 0.22513

| leg | price |
|---|---|
| Example WR A1 receiving_yards over 50.5 | 100 |
| Example WR A2 receiving_yards over 50.5 | 100 |
| Example WR A3 receiving_yards over 50.5 | 100 |

## slip_B at fanduel: decimal 6.9579, stake 2.24, P(win) 0.17205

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

P(shared all hit) 0.3972; P(A) 0.2251; P(B) 0.1720; P(both lose) 0.6028 (copula, 200000 draws)
Total stake 10.0 (quarter Kelly per slip (separately), total hard-capped at 10.0). Best case 52.04, worst case -10.0, EV 6.6544.

## Risk warnings
- RESEARCH ONLY: no NFL cash until NFL-49 and NFL-56 pass. Stakes below are hypothetical sizing for comparison.
- Full Kelly is extremely volatile: expect drawdowns of 50%+ of bankroll even with a true edge.
- Kelly is very sensitive to model error: overstating p by a few points turns a positive stake into a losing bet. Fractional Kelly (quarter or less) is the safer research default.
- Parlay payouts here are the product of best single-leg prices; books price SGPs lower, so real EV is lower.
- Hard stake cap applies after Kelly; correlation inputs are quarantined (not adopted) lessons.
