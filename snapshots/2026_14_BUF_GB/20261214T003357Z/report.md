# Locked snapshot BUF @ GB (2026_14_BUF_GB)

RESEARCH ONLY. projection_ready=false. Not a validated projection, not a pick, no stakes.

- Locked (UTC): 2026-12-14T00:33:57+00:00  | kickoff (UTC): 2026-12-14T01:20:00+00:00
- Engine: core/possession_engine_v0 + NFL-43 semantics; config `buf_gb_2026-12-13_data_only_nfl43`; code commit `ce4aa5ab25a193eae36bd748ad7724b6f9b06b49`
- Trials: 100,000 in 4 chunks, seed 125405860, runtime 1250.2 s
- History: weeks [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13] (strictly before week 14); PBP sha256 `e28cdf938bf53d0d...`

| | mean |
|---|---|
| GB points | 22.91 |
| BUF points | 29.72 |
| home margin | -6.81 (sd 14.22) |
| total | 52.64 (sd 13.26) |
| P(home win) / P(away win) / P(tie) | 0.311 / 0.683 / 0.0062 |
| P(OT) | 0.033 |
| penalties per game / yards home, away | 16.74 / 65.2, 64.9 |

## Against the frozen book lines (research comparison, not an edge claim)

| market | book | side | line | model P | book no-vig P |
|---|---|---|---|---|---|
| spread | fanduel | Buffalo Bills | -2.5 | 0.640 | 0.5188 |
| spread | pinnacle (ref) | Buffalo Bills | -2.5 | 0.640 | 0.5196 |
| spread | consensus (ref) | Buffalo Bills | -2.5 | 0.640 | 0.5174 |
| spread | draftkings | Buffalo Bills | -2.5 | 0.640 | 0.5164 |
| spread | betrivers | Buffalo Bills | -2.5 | 0.640 | 0.5181 |
| spread | betmgm | Buffalo Bills | -2.5 | 0.640 | 0.5174 |
| spread | bet365 | Buffalo Bills | -2.5 | 0.640 | 0.5217 |
| spread | williamhill_us | Buffalo Bills | -2.5 | 0.640 | 0.5174 |
| spread | open (ref) | Buffalo Bills | 1.5 | 0.713 | 0.5 |
| total | fanduel | Over | 51.5 | 0.513 | 0.4958 |
| total | pinnacle (ref) | Over | 51.5 | 0.513 | 0.5023 |
| total | consensus (ref) | Over | 51.5 | 0.513 | 0.4967 |
| total | draftkings | Over | 51.5 | 0.513 | 0.4967 |
| total | betrivers | Over | 51.5 | 0.513 | 0.4925 |
| total | betmgm | Over | 51.5 | 0.513 | 0.4978 |
| total | bet365 | Over | 51.5 | 0.513 | 0.4957 |
| total | williamhill_us | Over | 51.5 | 0.513 | 0.4935 |
| total | open (ref) | Over | 49.5 | 0.587 | 0.5 |
| moneyline | fanduel | Buffalo Bills |  | 0.687 | 0.5635 |
| moneyline | pinnacle (ref) | Buffalo Bills |  | 0.687 | 0.5782 |
| moneyline | consensus (ref) | Buffalo Bills |  | 0.687 | 0.579 |
| moneyline | open (ref) | Buffalo Bills |  | 0.687 | 0.4675 |
| moneyline | draftkings | Buffalo Bills |  | 0.687 | 0.579 |
| moneyline | betrivers | Buffalo Bills |  | 0.687 | 0.579 |
| moneyline | betmgm | Buffalo Bills |  | 0.687 | 0.5711 |
| moneyline | bet365 | Buffalo Bills |  | 0.687 | 0.5813 |
| moneyline | williamhill_us | Buffalo Bills |  | 0.687 | 0.5731 |

Market divergence: {'max_abs_moneyline_gap': 0.21958304404262385, 'flag': 'LARGE_DIVERGENCE_TREAT_AS_MODEL_ERROR_UNTIL_SHOWN_OTHERWISE'}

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
