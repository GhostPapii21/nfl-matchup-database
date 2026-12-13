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
