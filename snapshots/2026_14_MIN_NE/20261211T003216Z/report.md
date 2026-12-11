# Locked snapshot MIN @ NE (2026_14_MIN_NE)

RESEARCH ONLY. projection_ready=false. Not a validated projection, not a pick, no stakes.

- Locked (UTC): 2026-12-11T00:32:16+00:00  | kickoff (UTC): 2026-12-11T01:15:00+00:00
- Engine: core/possession_engine_v0 + NFL-43 semantics; config `min_ne_2026-12-10_data_only_nfl43`; code commit `f1006058fad68e85adce55bdf9ffe80ad4418832`
- Trials: 100,000 in 4 chunks, seed 1791889459, runtime 1401.0 s
- History: weeks [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13] (strictly before week 14); PBP sha256 `e28cdf938bf53d0d...`

| | mean |
|---|---|
| NE points | 22.41 |
| MIN points | 21.62 |
| home margin | 0.79 (sd 14.03) |
| total | 44.02 (sd 12.58) |
| P(home win) / P(away win) / P(tie) | 0.518 / 0.471 / 0.0108 |
| P(OT) | 0.043 |
| penalties per game / yards home, away | 12.59 / 49.2, 41.1 |

## Against the frozen book lines (research comparison, not an edge claim)

| market | book | side | line | model P | book no-vig P |
|---|---|---|---|---|---|
| spread | fanduel | Minnesota Vikings | -5.5 | 0.342 | 0.4896 |
| spread | pinnacle (ref) | Minnesota Vikings | -5.0 | 0.342 | 0.4942 |
| spread | draftkings | Minnesota Vikings | -4.5 | 0.355 | 0.5217 |
| spread | williamhill_us | Minnesota Vikings | -4.5 | 0.355 | 0.512 |
| spread | open (ref) | Minnesota Vikings | 4.5 | 0.606 | 0.5 |
| spread | bet365 | Minnesota Vikings | -5.5 | 0.342 | 0.4826 |
| spread | consensus (ref) | Minnesota Vikings | -5.0 | 0.342 | 0.5034 |
| spread | betrivers | Minnesota Vikings | -5.0 | 0.342 | 0.4957 |
| spread | betmgm | Minnesota Vikings | -5.0 | 0.342 | 0.5 |
| total | fanduel | Over | 39.5 | 0.638 | 0.5 |
| total | pinnacle (ref) | Over | 39.5 | 0.638 | 0.4977 |
| total | consensus (ref) | Over | 39.5 | 0.638 | 0.5064 |
| total | draftkings | Over | 39.5 | 0.638 | 0.5098 |
| total | betmgm | Over | 39.5 | 0.638 | 0.5022 |
| total | bet365 | Over | 39.5 | 0.638 | 0.5 |
| total | williamhill_us | Over | 39.5 | 0.638 | 0.5108 |
| total | open (ref) | Over | 43.5 | 0.509 | 0.5 |
| total | betrivers | Over | 40.0 | 0.600 | 0.4978 |
| moneyline | fanduel | Minnesota Vikings |  | 0.477 | 0.6806 |
| moneyline | pinnacle (ref) | Minnesota Vikings |  | 0.477 | 0.6766 |
| moneyline | consensus (ref) | Minnesota Vikings |  | 0.477 | 0.6806 |
| moneyline | draftkings | Minnesota Vikings |  | 0.477 | 0.6859 |
| moneyline | betrivers | Minnesota Vikings |  | 0.477 | 0.6704 |
| moneyline | betmgm | Minnesota Vikings |  | 0.477 | 0.6742 |
| moneyline | bet365 | Minnesota Vikings |  | 0.477 | 0.6806 |
| moneyline | williamhill_us | Minnesota Vikings |  | 0.477 | 0.6727 |

Market divergence: {'max_abs_moneyline_gap': 0.20936293038959986, 'flag': 'LARGE_DIVERGENCE_TREAT_AS_MODEL_ERROR_UNTIL_SHOWN_OTHERWISE'}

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
