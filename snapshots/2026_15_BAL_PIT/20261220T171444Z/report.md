# Locked snapshot BAL @ PIT (2026_15_BAL_PIT)

RESEARCH ONLY. projection_ready=false. Not a validated projection, not a pick, no stakes.

- Locked (UTC): 2026-12-20T17:14:44+00:00  | kickoff (UTC): 2026-12-20T18:00:00+00:00
- Engine: core/possession_engine_v0 + NFL-43 semantics; config `bal_pit_2026-12-20_data_only_nfl43`; code commit `78ea464562045096be52b2e588f42fe0a7532359`
- Trials: 100,000 in 4 chunks, seed 1405319830, runtime 986.5 s
- History: weeks [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14] (strictly before week 15); PBP sha256 `112fc1b5fccf9190...`

| | mean |
|---|---|
| PIT points | 21.24 |
| BAL points | 22.73 |
| home margin | -1.48 (sd 13.74) |
| total | 43.97 (sd 12.42) |
| P(home win) / P(away win) / P(tie) | 0.452 / 0.540 / 0.0086 |
| P(OT) | 0.040 |
| penalties per game / yards home, away | 13.20 / 44.9, 55.2 |

## Against the frozen book lines (research comparison, not an edge claim)

| market | book | side | line | model P | book no-vig P |
|---|---|---|---|---|---|
| spread | fanduel | Baltimore Ravens | 2.5 | 0.590 | 0.4812 |
| spread | pinnacle (ref) | Baltimore Ravens | 2.5 | 0.590 | 0.4884 |
| spread | consensus (ref) | Baltimore Ravens | 2.5 | 0.590 | 0.4892 |
| spread | draftkings | Baltimore Ravens | 2.5 | 0.590 | 0.4773 |
| spread | betrivers | Baltimore Ravens | 2.5 | 0.590 | 0.4695 |
| spread | betmgm | Baltimore Ravens | 2.5 | 0.590 | 0.4892 |
| spread | bet365 | Baltimore Ravens | 2.5 | 0.590 | 0.4892 |
| spread | williamhill_us | Baltimore Ravens | 2.5 | 0.590 | 0.4838 |
| spread | open (ref) | Baltimore Ravens | -2.5 | 0.491 | 0.5217 |
| total | fanduel | Over | 39.5 | 0.631 | 0.5 |
| total | pinnacle (ref) | Over | 39.5 | 0.631 | 0.5069 |
| total | consensus (ref) | Over | 39.5 | 0.631 | 0.5011 |
| total | draftkings | Over | 39.5 | 0.631 | 0.5108 |
| total | betrivers | Over | 39.5 | 0.631 | 0.5054 |
| total | betmgm | Over | 39.5 | 0.631 | 0.5022 |
| total | bet365 | Over | 39.5 | 0.631 | 0.5022 |
| total | williamhill_us | Over | 39.5 | 0.631 | 0.5032 |
| total | open (ref) | Over | 46.5 | 0.414 | 0.5 |
| moneyline | fanduel | Baltimore Ravens |  | 0.544 | 0.4258 |
| moneyline | pinnacle (ref) | Baltimore Ravens |  | 0.544 | 0.4295 |
| moneyline | consensus (ref) | Baltimore Ravens |  | 0.544 | 0.4344 |
| moneyline | draftkings | Baltimore Ravens |  | 0.544 | 0.4365 |
| moneyline | betrivers | Baltimore Ravens |  | 0.544 | 0.4129 |
| moneyline | betmgm | Baltimore Ravens |  | 0.544 | 0.4344 |
| moneyline | bet365 | Baltimore Ravens |  | 0.544 | 0.4329 |
| moneyline | williamhill_us | Baltimore Ravens |  | 0.544 | 0.4358 |

Market divergence: {'max_abs_moneyline_gap': 0.13149176921525124, 'flag': 'WITHIN_0.15'}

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
