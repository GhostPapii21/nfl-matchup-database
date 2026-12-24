# Locked snapshot NE @ KC (2026_15_NE_KC)

RESEARCH ONLY. projection_ready=false. Not a validated projection, not a pick, no stakes.

- Locked (UTC): 2026-12-22T00:47:17+00:00  | kickoff (UTC): 2026-12-22T01:15:00+00:00
- Engine: core/possession_engine_v0 + NFL-43 semantics; config `ne_kc_2026-12-21_data_only_nfl43`; code commit `8a0c8c03a7075c353916783a5469c1cfba9552fc`
- Trials: 100,000 in 4 chunks, seed 111237533, runtime 2297.1 s
- History: weeks [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14] (strictly before week 15); PBP sha256 `112fc1b5fccf9190...`

| | mean |
|---|---|
| KC points | 31.10 |
| NE points | 22.01 |
| home margin | 9.09 (sd 14.55) |
| total | 53.11 (sd 13.28) |
| P(home win) / P(away win) / P(tie) | 0.731 / 0.261 / 0.0074 |
| P(OT) | 0.035 |
| penalties per game / yards home, away | 13.80 / 57.3, 49.4 |

## Against the frozen book lines (research comparison, not an edge claim)

| market | book | side | line | model P | book no-vig P |
|---|---|---|---|---|---|
| spread | fanduel | New England Patriots | 10.5 | 0.542 | 0.5 |
| spread | pinnacle (ref) | New England Patriots | 10.5 | 0.542 | 0.5 |
| spread | consensus (ref) | New England Patriots | 10.5 | 0.542 | 0.5011 |
| spread | draftkings | New England Patriots | 10.5 | 0.542 | 0.4989 |
| spread | betrivers | New England Patriots | 10.5 | 0.542 | 0.5032 |
| spread | betmgm | New England Patriots | 10.5 | 0.542 | 0.4978 |
| spread | bet365 | New England Patriots | 10.5 | 0.542 | 0.5022 |
| spread | open (ref) | New England Patriots | 2.5 | 0.301 | 0.5 |
| spread | williamhill_us | New England Patriots | 11.0 | 0.542 | 0.5043 |
| total | fanduel | Over | 36.5 | 0.902 | 0.5 |
| total | pinnacle (ref) | Over | 37.0 | 0.875 | 0.4977 |
| total | draftkings | Over | 36.5 | 0.902 | 0.5291 |
| total | bet365 | Over | 36.5 | 0.902 | 0.5152 |
| total | open (ref) | Over | 45.5 | 0.704 | 0.5 |
| total | consensus (ref) | Over | 37.0 | 0.875 | 0.4978 |
| total | betrivers | Over | 37.0 | 0.875 | 0.4989 |
| total | betmgm | Over | 37.0 | 0.875 | 0.4978 |
| total | williamhill_us | Over | 37.0 | 0.875 | 0.4989 |
| moneyline | fanduel | New England Patriots |  | 0.263 | 0.1552 |
| moneyline | pinnacle (ref) | New England Patriots |  | 0.263 | 0.1768 |
| moneyline | consensus (ref) | New England Patriots |  | 0.263 | 0.1671 |
| moneyline | draftkings | New England Patriots |  | 0.263 | 0.1691 |
| moneyline | betrivers | New England Patriots |  | 0.263 | 0.1742 |
| moneyline | betmgm | New England Patriots |  | 0.263 | 0.1613 |
| moneyline | bet365 | New England Patriots |  | 0.263 | 0.1671 |
| moneyline | williamhill_us | New England Patriots |  | 0.263 | 0.1664 |

Market divergence: {'max_abs_moneyline_gap': 0.10809575563413631, 'flag': 'WITHIN_0.15'}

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
