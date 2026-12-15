# Locked snapshot PIT @ JAX (2026_14_PIT_JAX)

RESEARCH ONLY. projection_ready=false. Not a validated projection, not a pick, no stakes.

- Locked (UTC): 2026-12-15T00:28:21+00:00  | kickoff (UTC): 2026-12-15T01:15:00+00:00
- Engine: core/possession_engine_v0 + NFL-43 semantics; config `pit_jax_2026-12-14_data_only_nfl43`; code commit `0e1d94b73654de40ccc25b2da841d4c8bcbab958`
- Trials: 100,000 in 4 chunks, seed 276141149, runtime 1238.5 s
- History: weeks [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13] (strictly before week 14); PBP sha256 `e28cdf938bf53d0d...`

| | mean |
|---|---|
| JAX points | 24.94 |
| PIT points | 20.53 |
| home margin | 4.41 (sd 13.55) |
| total | 45.47 (sd 12.05) |
| P(home win) / P(away win) / P(tie) | 0.627 / 0.366 / 0.0075 |
| P(OT) | 0.038 |
| penalties per game / yards home, away | 12.86 / 62.5, 44.4 |

## Against the frozen book lines (research comparison, not an edge claim)

| market | book | side | line | model P | book no-vig P |
|---|---|---|---|---|---|
| spread | fanduel | Pittsburgh Steelers | 5.5 | 0.520 | 0.4812 |
| spread | pinnacle (ref) | Pittsburgh Steelers | 5.5 | 0.520 | 0.4988 |
| spread | consensus (ref) | Pittsburgh Steelers | 5.5 | 0.520 | 0.4935 |
| spread | draftkings | Pittsburgh Steelers | 5.5 | 0.520 | 0.4924 |
| spread | betrivers | Pittsburgh Steelers | 5.5 | 0.520 | 0.4925 |
| spread | betmgm | Pittsburgh Steelers | 5.5 | 0.520 | 0.4978 |
| spread | bet365 | Pittsburgh Steelers | 5.5 | 0.520 | 0.4978 |
| spread | williamhill_us | Pittsburgh Steelers | 5.5 | 0.520 | 0.4935 |
| spread | open (ref) | Pittsburgh Steelers | 3.0 | 0.422 | 0.5 |
| total | fanduel | Over | 37.5 | 0.731 | 0.5 |
| total | pinnacle (ref) | Over | 37.5 | 0.731 | 0.4954 |
| total | consensus (ref) | Over | 37.5 | 0.731 | 0.5 |
| total | draftkings | Over | 37.5 | 0.731 | 0.5033 |
| total | betmgm | Over | 37.5 | 0.731 | 0.4978 |
| total | bet365 | Over | 37.5 | 0.731 | 0.5 |
| total | williamhill_us | Over | 37.5 | 0.731 | 0.5011 |
| total | open (ref) | Over | 44.5 | 0.510 | 0.5 |
| moneyline | fanduel | Pittsburgh Steelers |  | 0.369 | 0.2956 |
| moneyline | pinnacle (ref) | Pittsburgh Steelers |  | 0.369 | 0.3032 |
| moneyline | consensus (ref) | Pittsburgh Steelers |  | 0.369 | 0.3049 |
| moneyline | open (ref) | Pittsburgh Steelers |  | 0.369 | 0.4066 |
| moneyline | draftkings | Pittsburgh Steelers |  | 0.369 | 0.3069 |
| moneyline | betrivers | Pittsburgh Steelers |  | 0.369 | 0.2903 |
| moneyline | betmgm | Pittsburgh Steelers |  | 0.369 | 0.3111 |
| moneyline | bet365 | Pittsburgh Steelers |  | 0.369 | 0.3042 |
| moneyline | williamhill_us | Pittsburgh Steelers |  | 0.369 | 0.3042 |

Market divergence: {'max_abs_moneyline_gap': 0.07822764259589515, 'flag': 'WITHIN_0.15'}

## Known limits
- Vertical slice: empirical team-only snap resampling + explicit same-team coarser fallbacks
- Clock costs use empirical median deltas when available else fixed means — not a situational clock model
- OT rule: official 2025 regular-season (both possess, then sudden death, ties allowed)
- No league silent pool; proposed pooling config default false
- W1-8 development set; no betting edge claim
- Inspired conceptually by NFLSimulatoR/nflfastR (MIT); no R source copied
- See FEATURE_MATRIX.md for unimplemented coverage/route/pressure fields
- NFL-43 still_unsupported (not invented): kick-play fouls, joint_producer penalties/return yards, blocked kicks/onside/fakes
- data_only config: no injury/inactive adjustment; Phase 15 inactives not applied to the sim
- team scores only; player yards are bootstrap credits, not a player projection model
