# Locked snapshot TB @ BAL (2026_14_TB_BAL)

RESEARCH ONLY. projection_ready=false. Not a validated projection, not a pick, no stakes.

- Locked (UTC): 2026-12-13T17:16:45+00:00  | kickoff (UTC): 2026-12-13T18:00:00+00:00
- Engine: core/possession_engine_v0 + NFL-43 semantics; config `tb_bal_2026-12-13_data_only_nfl43`; code commit `5b75f0f7f1364b675d74bf7ed54330c8774902b3`
- Trials: 100,000 in 4 chunks, seed 1031257582, runtime 1138.5 s
- History: weeks [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13] (strictly before week 14); PBP sha256 `e28cdf938bf53d0d...`

| | mean |
|---|---|
| BAL points | 22.68 |
| TB points | 20.00 |
| home margin | 2.68 (sd 13.96) |
| total | 42.68 (sd 12.31) |
| P(home win) / P(away win) / P(tie) | 0.571 / 0.418 / 0.0110 |
| P(OT) | 0.047 |
| penalties per game / yards home, away | 14.54 / 55.4, 43.9 |

## Against the frozen book lines (research comparison, not an edge claim)

| market | book | side | line | model P | book no-vig P |
|---|---|---|---|---|---|
| spread | fanduel | Tampa Bay Buccaneers | 2.5 | 0.466 | 0.5 |
| spread | pinnacle (ref) | Tampa Bay Buccaneers | 2.0 | 0.451 | 0.4942 |
| spread | consensus (ref) | Tampa Bay Buccaneers | 2.5 | 0.466 | 0.5011 |
| spread | draftkings | Tampa Bay Buccaneers | 2.5 | 0.466 | 0.5033 |
| spread | betrivers | Tampa Bay Buccaneers | 2.5 | 0.466 | 0.4946 |
| spread | bet365 | Tampa Bay Buccaneers | 2.5 | 0.466 | 0.5087 |
| spread | williamhill_us | Tampa Bay Buccaneers | 2.5 | 0.466 | 0.4978 |
| spread | betmgm | Tampa Bay Buccaneers | 2.0 | 0.451 | 0.4957 |
| spread | open (ref) | Tampa Bay Buccaneers | 6.0 | 0.562 | 0.5 |
| total | fanduel | Over | 43.5 | 0.469 | 0.4958 |
| total | pinnacle (ref) | Over | 44.0 | 0.415 | 0.4922 |
| total | consensus (ref) | Over | 43.5 | 0.469 | 0.4967 |
| total | draftkings | Over | 43.5 | 0.469 | 0.4967 |
| total | betrivers | Over | 43.5 | 0.469 | 0.4957 |
| total | betmgm | Over | 43.5 | 0.469 | 0.5022 |
| total | bet365 | Over | 43.5 | 0.469 | 0.4957 |
| total | williamhill_us | Over | 43.5 | 0.469 | 0.5 |
| total | open (ref) | Over | 48.5 | 0.299 | 0.5 |
| moneyline | fanduel | Tampa Bay Buccaneers |  | 0.423 | 0.4493 |
| moneyline | pinnacle (ref) | Tampa Bay Buccaneers |  | 0.423 | 0.4452 |
| moneyline | consensus (ref) | Tampa Bay Buccaneers |  | 0.423 | 0.4486 |
| moneyline | draftkings | Tampa Bay Buccaneers |  | 0.423 | 0.4486 |
| moneyline | betrivers | Tampa Bay Buccaneers |  | 0.423 | 0.4392 |
| moneyline | betmgm | Tampa Bay Buccaneers |  | 0.423 | 0.4474 |
| moneyline | bet365 | Tampa Bay Buccaneers |  | 0.423 | 0.4493 |
| moneyline | williamhill_us | Tampa Bay Buccaneers |  | 0.423 | 0.4505 |

Market divergence: {'max_abs_moneyline_gap': 0.027897142539358377, 'flag': 'WITHIN_0.15'}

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
