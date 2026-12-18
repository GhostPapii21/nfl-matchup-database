# Locked snapshot SF @ LAC (2026_15_SF_LAC)

RESEARCH ONLY. projection_ready=false. Not a validated projection, not a pick, no stakes.

- Locked (UTC): 2026-12-18T00:32:49+00:00  | kickoff (UTC): 2026-12-18T01:15:00+00:00
- Engine: core/possession_engine_v0 + NFL-43 semantics; config `sf_lac_2026-12-17_data_only_nfl43`; code commit `fc52eed6feb282a31e9b1c8a4cb78b8903a6b251`
- Trials: 100,000 in 4 chunks, seed 985098027, runtime 1418.7 s
- History: weeks [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14] (strictly before week 15); PBP sha256 `112fc1b5fccf9190...`

| | mean |
|---|---|
| LAC points | 16.70 |
| SF points | 34.51 |
| home margin | -17.81 (sd 14.18) |
| total | 51.20 (sd 12.90) |
| P(home win) / P(away win) / P(tie) | 0.101 / 0.895 / 0.0036 |
| P(OT) | 0.018 |
| penalties per game / yards home, away | 13.66 / 54.5, 50.1 |

## Against the frozen book lines (research comparison, not an edge claim)

| market | book | side | line | model P | book no-vig P |
|---|---|---|---|---|---|
| spread | fanduel | San Francisco 49ers | -9.5 | 0.726 | 0.5104 |
| spread | pinnacle (ref) | San Francisco 49ers | -9.5 | 0.726 | 0.4988 |
| spread | consensus (ref) | San Francisco 49ers | -9.5 | 0.726 | 0.5055 |
| spread | draftkings | San Francisco 49ers | -9.5 | 0.726 | 0.5033 |
| spread | betmgm | San Francisco 49ers | -9.5 | 0.726 | 0.507 |
| spread | bet365 | San Francisco 49ers | -9.5 | 0.726 | 0.5087 |
| spread | williamhill_us | San Francisco 49ers | -9.5 | 0.726 | 0.5087 |
| spread | open (ref) | San Francisco 49ers | 2.5 | 0.916 | 0.5 |
| spread | betrivers | San Francisco 49ers | -10.0 | 0.694 | 0.4903 |
| total | fanduel | Over | 50.5 | 0.515 | 0.5 |
| total | pinnacle (ref) | Over | 50.5 | 0.515 | 0.4977 |
| total | consensus (ref) | Over | 50.5 | 0.515 | 0.5033 |
| total | draftkings | Over | 50.5 | 0.515 | 0.5164 |
| total | betmgm | Over | 50.5 | 0.515 | 0.5022 |
| total | bet365 | Over | 50.5 | 0.515 | 0.5022 |
| total | williamhill_us | Over | 50.5 | 0.515 | 0.514 |
| total | open (ref) | Over | 47.5 | 0.598 | 0.5 |
| total | betrivers | Over | 51.0 | 0.472 | 0.4925 |
| moneyline | fanduel | San Francisco 49ers |  | 0.898 | 0.8119 |
| moneyline | pinnacle (ref) | San Francisco 49ers |  | 0.898 | 0.7835 |
| moneyline | consensus (ref) | San Francisco 49ers |  | 0.898 | 0.8082 |
| moneyline | draftkings | San Francisco 49ers |  | 0.898 | 0.8108 |
| moneyline | betrivers | San Francisco 49ers |  | 0.898 | 0.8232 |
| moneyline | betmgm | San Francisco 49ers |  | 0.898 | 0.8065 |
| moneyline | bet365 | San Francisco 49ers |  | 0.898 | 0.8045 |
| moneyline | williamhill_us | San Francisco 49ers |  | 0.898 | 0.8033 |

Market divergence: {'max_abs_moneyline_gap': 0.11491123277497317, 'flag': 'WITHIN_0.15'}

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
