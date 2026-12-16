# Game situations as multipliers on the receiver projection (Nov 22, 2026)

`test_context.py` tests 13 pre-game situations as multipliers on the base yards/targets projection (fit 2022-2024,
tested 2025-2026). Results: `results.json`. In that study, `lose2` (team lost its previous two games) was the one
situation that looked real: receiving yards x0.95 (95% CI 0.912-0.988), targets x0.958.

## Re-test on new games, Dec 16, 2026: did not hold

`retest_lose2.py` -> `retest_lose2.json`.
- **Data:** nflverse refreshed through 2026 Week 14 with `pregame.sources.fetch_all`. The receiver rows were rebuilt
  (`research/receiver_volatility_2026-11-14/build_table.py`).
- **Fit:** everything before 2026 Week 11 (10,148 receiver-games).
- **Test:** 2026 Weeks 11-14 only (656 receiver-games, 179 of them on teams with 2+ straight losses, 31 team-games).

**Rule, fixed before running:** add it to the model only if `lose2` is significant on Weeks 11-14 in the same direction,
about -5% receiving yards.

| | Fit, before W11 | Test, W11-14 |
|---|---|---|
| Receiving yards | x0.953 (0.916-0.991), z -2.4 | **x1.143 (0.987-1.324), z +1.79** |
| Targets | x0.962 (0.935-0.990), z -2.7 | x0.995 (0.888-1.115), z -0.08 |
| Raw actual / projection | | 1.11 with a losing streak vs 0.99 without |

- On the new weeks, receivers on losing teams gained more yards than projected, not fewer. That is the opposite
  direction, though not significant.
- Adding `lose2` made the held-out fit worse:
  - Yards deviance went from 15,854 to 15,916.
  - With all 13 situations, it reached 15,971.
- **Decision: DID_NOT_HOLD.** `lose2` is not added to `dashboard/opportunity.py`.
- The earlier -5% was probably noise or a 2022-2025 pattern. A trailing team throws more late in games, which pushes
  the other way.
- Small sample: four weeks and 31 team-games. Re-check at season end only if wanted. No change is pending.
