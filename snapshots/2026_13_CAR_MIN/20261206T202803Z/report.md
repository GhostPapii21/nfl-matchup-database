# Locked snapshot CAR @ MIN (2026_13_CAR_MIN)

RESEARCH ONLY. projection_ready=false. Not a validated projection, not a pick, no stakes.

- Locked (UTC): 2026-12-06T20:28:03+00:00  | kickoff (UTC): 2026-12-06T21:25:00+00:00
- Engine: core/possession_engine_v0 + NFL-43 semantics; config `car_min_2026-12-06_data_only_nfl43`; code commit `9663e396e618827a75591c02f2b8866cbbc9cac3`
- Trials: 100,000 in 4 chunks, seed 1690415827, runtime 1032.4 s
- History: weeks [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12] (strictly before week 13); PBP sha256 `a1ac625b5bc388f4...`

| | mean |
|---|---|
| MIN points | 19.33 |
| CAR points | 24.79 |
| home margin | -5.46 (sd 13.85) |
| total | 44.12 (sd 12.16) |
| P(home win) / P(away win) / P(tie) | 0.344 / 0.649 / 0.0075 |
| P(OT) | 0.035 |
| penalties per game / yards home, away | 12.47 / 41.3, 54.9 |

## Against the frozen book lines (research comparison, not an edge claim)

| market | book | side | line | model P | book no-vig P |
|---|---|---|---|---|---|
| spread | fanduel | Carolina Panthers | 7.0 | 0.796 | 0.5108 |
| spread | pinnacle (ref) | Carolina Panthers | 6.5 | 0.796 | 0.4942 |
| spread | consensus (ref) | Carolina Panthers | 7.0 | 0.796 | 0.4989 |
| spread | betmgm | Carolina Panthers | 7.0 | 0.796 | 0.5169 |
| spread | draftkings | Carolina Panthers | 6.5 | 0.796 | 0.4892 |
| spread | betrivers | Carolina Panthers | 6.5 | 0.796 | 0.5021 |
| spread | bet365 | Carolina Panthers | 6.5 | 0.796 | 0.4913 |
| spread | williamhill_us | Carolina Panthers | 6.5 | 0.796 | 0.488 |
| spread | open (ref) | Carolina Panthers | 3.5 | 0.732 | 0.5 |
| total | fanduel | Over | 44.5 | 0.468 | 0.5 |
| total | pinnacle (ref) | Over | 45.0 | 0.445 | 0.4977 |
| total | consensus (ref) | Over | 44.5 | 0.468 | 0.5021 |
| total | draftkings | Over | 44.5 | 0.468 | 0.5076 |
| total | betrivers | Over | 44.5 | 0.468 | 0.4915 |
| total | bet365 | Over | 44.5 | 0.468 | 0.5 |
| total | williamhill_us | Over | 44.5 | 0.468 | 0.5011 |
| total | open (ref) | Over | 42.5 | 0.549 | 0.5 |
| total | betmgm | Over | 45.0 | 0.445 | 0.4978 |
| moneyline | fanduel | Carolina Panthers |  | 0.654 | 0.2742 |
| moneyline | pinnacle (ref) | Carolina Panthers |  | 0.654 | 0.2785 |
| moneyline | consensus (ref) | Carolina Panthers |  | 0.654 | 0.2757 |
| moneyline | open (ref) | Carolina Panthers |  | 0.654 | 0.3631 |
| moneyline | draftkings | Carolina Panthers |  | 0.654 | 0.286 |
| moneyline | betrivers | Carolina Panthers |  | 0.654 | 0.2823 |
| moneyline | betmgm | Carolina Panthers |  | 0.654 | 0.2759 |
| moneyline | bet365 | Carolina Panthers |  | 0.654 | 0.2742 |
| moneyline | williamhill_us | Carolina Panthers |  | 0.654 | 0.2742 |

Market divergence: {'max_abs_moneyline_gap': 0.3794961844213157, 'flag': 'LARGE_DIVERGENCE_TREAT_AS_MODEL_ERROR_UNTIL_SHOWN_OTHERWISE'}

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
