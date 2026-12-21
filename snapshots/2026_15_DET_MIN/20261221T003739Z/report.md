# Locked snapshot DET @ MIN (2026_15_DET_MIN)

RESEARCH ONLY. projection_ready=false. Not a validated projection, not a pick, no stakes.

- Locked (UTC): 2026-12-21T00:37:39+00:00  | kickoff (UTC): 2026-12-21T01:20:00+00:00
- Engine: core/possession_engine_v0 + NFL-43 semantics; config `det_min_2026-12-20_data_only_nfl43`; code commit `68e1892ff0007371675431adc33aaa952804a3e3`
- Trials: 100,000 in 4 chunks, seed 1025273468, runtime 1420.6 s
- History: weeks [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14] (strictly before week 15); PBP sha256 `112fc1b5fccf9190...`

| | mean |
|---|---|
| MIN points | 17.76 |
| DET points | 28.78 |
| home margin | -11.02 (sd 13.51) |
| total | 46.54 (sd 12.39) |
| P(home win) / P(away win) / P(tie) | 0.202 / 0.791 / 0.0072 |
| P(OT) | 0.032 |
| penalties per game / yards home, away | 11.39 / 40.2, 45.6 |

## Against the frozen book lines (research comparison, not an edge claim)

| market | book | side | line | model P | book no-vig P |
|---|---|---|---|---|---|
| spread | fanduel | Detroit Lions | 3.5 | 0.852 | 0.4896 |
| spread | pinnacle (ref) | Detroit Lions | 4.0 | 0.852 | 0.5046 |
| spread | consensus (ref) | Detroit Lions | 3.5 | 0.852 | 0.5011 |
| spread | draftkings | Detroit Lions | 3.5 | 0.852 | 0.5055 |
| spread | betrivers | Detroit Lions | 3.5 | 0.852 | 0.4978 |
| spread | bet365 | Detroit Lions | 3.5 | 0.852 | 0.4978 |
| spread | williamhill_us | Detroit Lions | 3.5 | 0.852 | 0.4945 |
| spread | open (ref) | Detroit Lions | -1.5 | 0.773 | 0.5 |
| spread | betmgm | Detroit Lions | 4.0 | 0.852 | 0.5077 |
| total | fanduel | Over | 46.5 | 0.500 | 0.5104 |
| total | pinnacle (ref) | Over | 46.5 | 0.500 | 0.4932 |
| total | consensus (ref) | Over | 46.5 | 0.500 | 0.5022 |
| total | open (ref) | Over | 46.5 | 0.500 | 0.5 |
| total | draftkings | Over | 46.5 | 0.500 | 0.5011 |
| total | betmgm | Over | 46.5 | 0.500 | 0.5022 |
| total | bet365 | Over | 46.5 | 0.500 | 0.5022 |
| total | williamhill_us | Over | 46.5 | 0.500 | 0.5011 |
| total | betrivers | Over | 46.0 | 0.500 | 0.5032 |
| moneyline | fanduel | Detroit Lions |  | 0.796 | 0.3589 |
| moneyline | pinnacle (ref) | Detroit Lions |  | 0.796 | 0.357 |
| moneyline | consensus (ref) | Detroit Lions |  | 0.796 | 0.3656 |
| moneyline | draftkings | Detroit Lions |  | 0.796 | 0.3708 |
| moneyline | betrivers | Detroit Lions |  | 0.796 | 0.3744 |
| moneyline | betmgm | Detroit Lions |  | 0.796 | 0.3614 |
| moneyline | bet365 | Detroit Lions |  | 0.796 | 0.3665 |
| moneyline | williamhill_us | Detroit Lions |  | 0.796 | 0.3669 |

Market divergence: {'max_abs_moneyline_gap': 0.43944644997532256, 'flag': 'QUARANTINE_LIKELY_MODEL_ERROR'}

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
