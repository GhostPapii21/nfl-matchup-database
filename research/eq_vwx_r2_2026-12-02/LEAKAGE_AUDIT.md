# Leakage audit, 2024 weeks 10-18 (round 2, refs NFL-75)

Run before any round-2 2024 score was computed: `PYTHONPATH=. python3 research/eq_vwx_r2_2026-12-02/leakage_audit.py`.
Raw output: `leakage_audit.json`.

## Check 1: perturbation identity (all 9 weeks)
For each target week w = 10..18, every 2024 play at week >= w was corrupted in a copy of the play-by-play: yards +37,
air yards +11, completions flipped, run/pass flipped, score differential flipped, and receivers/rushers shuffled. All 20
point-in-time state items were then rebuilt from the real data and from the corrupted copy, and their hashes compared:

| item | covers |
|---|---|
| W.rate_team | team targets per game (`rate_team`) |
| W.def_allow_pos(round1) / W2.def_share | `def_allow_pos` (round-1 count-based and round-2 share-based) |
| W.target_share, W.player_table | target share, catch rate, explosive rate, deep rate, **aDOT**, ordinary mean |
| W.league_per_catch_pools, W.league_rates, W.own_catches | league per-catch empiricals, league cr/explosive/deep/aDOT |
| W2.opp_rel, W2.cv_pos/adot_pos/cr_pos | opponent pass volume allowed; league CV, aDOT, cr by position |
| X.run_model, X.team_plays, X.league_carry_pool, X.ypc_shrunk, X.carry_share | round-1 X inputs, including league carry empiricals |
| X2.team_intercepts, X2.explosive_rate_p_exp, X2.lg_p_exp, X2.short/explosive_pools, X2.roles | round-2 X inputs, including **explosive rates** |

**Result: 0 of 20 items changed in all 9 weeks (`all_identical: true`).** As a control, the same corruption applied at the
week w+1 cutoff (which is allowed to see week w) changed 19 of 20 items. So the test can detect leakage, and none is present.
(The one control item that does not change is `X.team_plays`, the team play counts. The corruption swaps run/pass and alters yards, but it never adds or removes plays, so the counts are identical by construction.)

## Check 2: sim_v7 walk-forward (the mc baseline and the proxy lines)
`inputs/bt24.log` cutoffs vs the first game date of each 2024 week: weeks 10-18 all have cutoff = first game date, and
sim_v7 reads only `game_date < cutoff` (`engines/sim_v7/data.py`). So it is strictly pre-game.

## Constants and inputs that touch 2024 (listed in full)
| item | finding | action |
|---|---|---|
| X margin SD `sigma` (round 1: 13.2243) | computed over REG seasons **< 2025, which includes 2024 results**. This is a small full-season leak into the round-1 X model on the 2024 block. | Round 2 uses seasons 1999-2023 only: 13.2499. The round-1 X_script reference is rebuilt as frozen (13.2243) so it reproduces round 1 exactly; its 2024 numbers carry this caveat. |
| 2025 fit-block states (`window`, prior season weight 0.5) | include 2024 plays as **features** for 2025 rows (never as targets) | Kept as in round 1. The 2024 outcomes are never a fitting target. Disclosed because the 2024 block informs 2025 inputs indirectly. |
| round-1 / round-2 volume law | fitted on 2025 weeks 4-18 team-games, rates using 2024 as prior season (features only) | as above |
| `fixtures/players.parquet` positions | static (current) position labels | Not point-in-time. It only affects WR/TE/RB grouping, same as round 1. Disclosed. |
| `games.csv` spread_line / total_line | nflverse pregame closing lines | known at kickoff; allowed |
| 2023 play-by-play | not loaded | 2024 states use only 2024 weeks < w (thinner than 2025 states, which also carry 2024 at weight 0.5). Disclosed as a block asymmetry. |
| V events (2024) | base = up to 4 played games before the absence; practice status / injury from that week's pregame report; outcome = return-game usage | Point-in-time. Part B is conditional on being active by design. |

**Verdict:** no full-season 2024 leakage in def_allow_pos, rate_team, league empiricals, explosive rates or aDOT. The one leak found
(the round-1 X margin SD includes 2024 results) is fixed for round 2 and disclosed for the round-1 reference.
