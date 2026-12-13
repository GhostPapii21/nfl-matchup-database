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

# Slip generator - EXAMPLE - 6 legs

**SHADOW / RESEARCH ONLY - generator rules NOT adopted; projection_ready=false; no NFL cash until NFL-49 and NFL-56 pass; not a bet recommendation**

Generated 2026-12-12 11:24 PM ET | as_of 2026-12-20 | inputs pulled EXAMPLE | **EXAMPLE DATA (fixture), not real**

## EXAMPLE-6L-1 (SHADOW)

Hit rate: independent 0.0568 | correlation-adjusted 0.0568 (se 0.0) | payout +6300 at best prices | EV indep +2.635, corr +2.635
Historical 5+-leg slips: 8/49 (Wilson [0.085, 0.29], through 2026-12-10; context only)

| leg | rung | model p | no-vig fair | edge | best book/price | books | flags |
|---|---|---|---|---|---|---|---|
| Example WR A1 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |
| Example WR B1 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |
| Example WR A2 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |
| Example WR B2 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |
| Example WR A3 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |
| Example WR B3 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |

Stake (quarter Kelly, bankroll 1000.0): raw 10.46, cap 10.0, stake 10.0 (CAPPED). hypothetical research sizing; no NFL cash
Correlated Leg Rules check (reference only): correlation tax ratio unknown (no SGP price / straight prices supplied; payout is the product of best single-leg prices)

Pre-mortem: Weakest leg: Example WR A1 receiving_yards over 50.5 (p 0.62).

## EXAMPLE-6L-2 (SHADOW)

Hit rate: independent 0.0568 | correlation-adjusted 0.0568 (se 0.0) | payout +6300 at best prices | EV indep +2.635, corr +2.635
Historical 5+-leg slips: 8/49 (Wilson [0.085, 0.29], through 2026-12-10; context only)

| leg | rung | model p | no-vig fair | edge | best book/price | books | flags |
|---|---|---|---|---|---|---|---|
| Example WR A1 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |
| Example WR B1 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |
| Example WR A2 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |
| Example WR A4 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |
| Example WR B4 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |
| Example WR A5 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |

Stake (quarter Kelly, bankroll 1000.0): raw 10.46, cap 10.0, stake 10.0 (CAPPED). hypothetical research sizing; no NFL cash
Correlated Leg Rules check (reference only): correlation tax ratio unknown (no SGP price / straight prices supplied; payout is the product of best single-leg prices)

Pre-mortem: Weakest leg: Example WR A1 receiving_yards over 50.5 (p 0.62).

## EXAMPLE-6L-3 (SHADOW)

Hit rate: independent 0.0568 | correlation-adjusted 0.0568 (se 0.0) | payout +6300 at best prices | EV indep +2.635, corr +2.635
Historical 5+-leg slips: 8/49 (Wilson [0.085, 0.29], through 2026-12-10; context only)

| leg | rung | model p | no-vig fair | edge | best book/price | books | flags |
|---|---|---|---|---|---|---|---|
| Example WR A1 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |
| Example WR B2 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |
| Example WR A3 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |
| Example WR A4 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |
| Example WR B4 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |
| Example WR B5 receiving_yards over 50.5 | main: main line; read not strong (edge +0.120) | 0.62 | 0.5 | +0.120 (vs no-vig fair) | draftkings 100 | fanduel -110, draftkings 100, betmgm -115 |  |

Stake (quarter Kelly, bankroll 1000.0): raw 10.46, cap 10.0, stake 10.0 (CAPPED). hypothetical research sizing; no NFL cash
Correlated Leg Rules check (reference only): correlation tax ratio unknown (no SGP price / straight prices supplied; payout is the product of best single-leg prices)

Pre-mortem: Weakest leg: Example WR A1 receiving_yards over 50.5 (p 0.62).

## Risk warnings

- RESEARCH ONLY: no NFL cash until NFL-49 and NFL-56 pass. Stakes below are hypothetical sizing for comparison.
- Full Kelly is extremely volatile: expect drawdowns of 50%+ of bankroll even with a true edge.
- Kelly is very sensitive to model error: overstating p by a few points turns a positive stake into a losing bet. Fractional Kelly (quarter or less) is the safer research default.
- Parlay payouts here are the product of best single-leg prices; books price SGPs lower, so real EV is lower.
- Hard stake cap applies after Kelly; correlation inputs are quarantined (not adopted) lessons.

## Excluded (4)

| leg | reasons |
|---|---|
| Example QB passing_yards over 230.5 | banned market passing_yards: passing yards never go on NFL slips |
| Example RB rushing_yards over 60.5 | RB carry share 42% < 50%: don't play |
| Example WR Suspect receiving_yards over 40.5 | MODEL-SUSPECT: median 60.0 is 19.5 yd off line 40.5 (>= 12) |
| Example WR NoGate receiving_yards over 40.5 | 3-of-4 model gate unknown (unknown is not a pass) |
