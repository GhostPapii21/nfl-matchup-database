# Locked snapshot LA @ SF (2026_14_LA_SF)

RESEARCH ONLY. projection_ready=false. Not a validated projection, not a pick, no stakes.

- Locked (UTC): 2026-12-13T20:47:25+00:00  | kickoff (UTC): 2026-12-13T21:25:00+00:00
- Engine: core/possession_engine_v0 + NFL-43 semantics; config `la_sf_2026-12-13_data_only_nfl43`; code commit `a737c71c9e5758728a53813f69718b0fd61d29e9`
- Trials: 100,000 in 4 chunks, seed 1765734851, runtime 1197.7 s
- History: weeks [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13] (strictly before week 14); PBP sha256 `e28cdf938bf53d0d...`

| | mean |
|---|---|
| SF points | 30.54 |
| LA points | 25.09 |
| home margin | 5.45 (sd 14.51) |
| total | 55.62 (sd 13.17) |
| P(home win) / P(away win) / P(tie) | 0.641 / 0.350 / 0.0086 |
| P(OT) | 0.041 |
| penalties per game / yards home, away | 12.98 / 49.2, 55.6 |

## Against the frozen book lines (research comparison, not an edge claim)

| market | book | side | line | model P | book no-vig P |
|---|---|---|---|---|---|
| spread | fanduel | Los Angeles Rams | 5.5 | 0.484 | 0.5 |
| spread | pinnacle (ref) | Los Angeles Rams | 5.0 | 0.471 | 0.4965 |
| spread | consensus (ref) | Los Angeles Rams | 5.5 | 0.484 | 0.5 |
| spread | betrivers | Los Angeles Rams | 5.5 | 0.484 | 0.5 |
| spread | bet365 | Los Angeles Rams | 5.5 | 0.484 | 0.5108 |
| spread | williamhill_us | Los Angeles Rams | 5.5 | 0.484 | 0.5108 |
| spread | draftkings | Los Angeles Rams | 4.5 | 0.471 | 0.4924 |
| spread | open (ref) | Los Angeles Rams | -1.5 | 0.323 | 0.5108 |
| spread | betmgm | Los Angeles Rams | 5.0 | 0.471 | 0.5 |
| total | fanduel | Over | 46.5 | 0.759 | 0.5 |
| total | pinnacle (ref) | Over | 46.5 | 0.759 | 0.4954 |
| total | consensus (ref) | Over | 46.5 | 0.759 | 0.4956 |
| total | draftkings | Over | 46.5 | 0.759 | 0.4924 |
| total | betrivers | Over | 46.5 | 0.759 | 0.4968 |
| total | bet365 | Over | 46.5 | 0.759 | 0.4935 |
| total | williamhill_us | Over | 46.5 | 0.759 | 0.5 |
| total | open (ref) | Over | 49.5 | 0.677 | 0.5 |
| total | betmgm | Over | 46.0 | 0.759 | 0.5022 |
| moneyline | fanduel | Los Angeles Rams |  | 0.353 | 0.3194 |
| moneyline | pinnacle (ref) | Los Angeles Rams |  | 0.353 | 0.3149 |
| moneyline | consensus (ref) | Los Angeles Rams |  | 0.353 | 0.325 |
| moneyline | draftkings | Los Angeles Rams |  | 0.353 | 0.3235 |
| moneyline | betrivers | Los Angeles Rams |  | 0.353 | 0.3182 |
| moneyline | betmgm | Los Angeles Rams |  | 0.353 | 0.3258 |
| moneyline | bet365 | Los Angeles Rams |  | 0.353 | 0.3296 |
| moneyline | williamhill_us | Los Angeles Rams |  | 0.353 | 0.3194 |

Market divergence: {'max_abs_moneyline_gap': 0.038193667413100874, 'flag': 'WITHIN_0.15'}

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
