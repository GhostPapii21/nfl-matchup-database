# Locked snapshot HOU @ PIT (2026_13_HOU_PIT)

RESEARCH ONLY. projection_ready=false. Not a validated projection, not a pick, no stakes.

- Locked (UTC): 2026-12-07T00:37:32+00:00  | kickoff (UTC): 2026-12-07T01:20:00+00:00
- Engine: core/possession_engine_v0 + NFL-43 semantics; config `hou_pit_2026-12-06_data_only_nfl43`; code commit `abed1db29dbfdbc3b0a512770f2637e31b9484b5`
- Trials: 100,000 in 4 chunks, seed 1557176883, runtime 1528.2 s
- History: weeks [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12] (strictly before week 13); PBP sha256 `a1ac625b5bc388f4...`

| | mean |
|---|---|
| PIT points | 19.68 |
| HOU points | 24.22 |
| home margin | -4.54 (sd 13.40) |
| total | 43.89 (sd 12.00) |
| P(home win) / P(away win) / P(tie) | 0.360 / 0.631 / 0.0085 |
| P(OT) | 0.041 |
| penalties per game / yards home, away | 12.04 / 45.8, 51.3 |

## Against the frozen book lines (research comparison, not an edge claim)

| market | book | side | line | model P | book no-vig P |
|---|---|---|---|---|---|
| spread | fanduel | Houston Texans | -1.5 | 0.602 | 0.5 |
| spread | pinnacle (ref) | Houston Texans | -1.5 | 0.602 | 0.5046 |
| spread | draftkings | Houston Texans | -2.5 | 0.586 | 0.4858 |
| spread | betrivers | Houston Texans | -2.5 | 0.586 | 0.4968 |
| spread | open (ref) | Houston Texans | -1.5 | 0.602 | 0.5 |
| spread | bet365 | Houston Texans | -1.5 | 0.602 | 0.5022 |
| spread | consensus (ref) | Houston Texans | -2.0 | 0.586 | 0.5 |
| spread | betmgm | Houston Texans | -2.0 | 0.586 | 0.4978 |
| spread | williamhill_us | Houston Texans | -2.0 | 0.586 | 0.4892 |
| total | fanduel | Over | 36.5 | 0.723 | 0.4958 |
| total | pinnacle (ref) | Over | 36.0 | 0.723 | 0.509 |
| total | consensus (ref) | Over | 36.5 | 0.723 | 0.5011 |
| total | draftkings | Over | 36.5 | 0.723 | 0.5033 |
| total | betrivers | Over | 36.5 | 0.723 | 0.5054 |
| total | betmgm | Over | 36.5 | 0.723 | 0.4978 |
| total | bet365 | Over | 36.5 | 0.723 | 0.4957 |
| total | williamhill_us | Over | 36.5 | 0.723 | 0.5043 |
| total | open (ref) | Over | 41.5 | 0.561 | 0.5 |
| moneyline | fanduel | Houston Texans |  | 0.636 | 0.537 |
| moneyline | pinnacle (ref) | Houston Texans |  | 0.636 | 0.5369 |
| moneyline | consensus (ref) | Houston Texans |  | 0.636 | 0.5416 |
| moneyline | open (ref) | Houston Texans |  | 0.636 | 0.5261 |
| moneyline | draftkings | Houston Texans |  | 0.636 | 0.5427 |
| moneyline | betrivers | Houston Texans |  | 0.636 | 0.5404 |
| moneyline | betmgm | Houston Texans |  | 0.636 | 0.5427 |
| moneyline | bet365 | Houston Texans |  | 0.636 | 0.5366 |
| moneyline | williamhill_us | Houston Texans |  | 0.636 | 0.5522 |

Market divergence: {'max_abs_moneyline_gap': 0.1103259851334859, 'flag': 'WITHIN_0.15'}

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
