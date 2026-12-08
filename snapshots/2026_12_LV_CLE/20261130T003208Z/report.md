# Locked snapshot LV @ CLE (2026_12_LV_CLE)

RESEARCH ONLY. projection_ready=false. Not a validated projection, not a pick, no stakes.

- Locked (UTC): 2026-11-30T00:32:08+00:00  | kickoff (UTC): 2026-11-30T01:20:00+00:00
- Engine: core/possession_engine_v0 + NFL-43 semantics; config `lv_cle_2026-11-29_data_only_nfl43`; code commit `60955a441cf82a0247616c4ebf723707e45ccebc`
- Trials: 100,000 in 4 chunks, seed 1286330650, runtime 1220.2 s
- History: weeks [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11] (strictly before week 12); PBP sha256 `7232b5520edfe2a9...`

| | mean |
|---|---|
| CLE points | 22.26 |
| LV points | 23.98 |
| home margin | -1.72 (sd 13.89) |
| total | 46.24 (sd 12.78) |
| P(home win) / P(away win) / P(tie) | 0.444 / 0.548 / 0.0082 |
| P(OT) | 0.039 |
| penalties per game / yards home, away | 14.62 / 54.5, 44.0 |

## Against the frozen book lines (research comparison, not an edge claim)

| market | book | side | line | model P | book no-vig P |
|---|---|---|---|---|---|
| spread | fanduel | Las Vegas Raiders | 5.5 | 0.685 | 0.4812 |
| spread | pinnacle (ref) | Las Vegas Raiders | 6.0 | 0.685 | 0.4954 |
| spread | consensus (ref) | Las Vegas Raiders | 6.5 | 0.714 | 0.5 |
| spread | draftkings | Las Vegas Raiders | 6.5 | 0.714 | 0.5076 |
| spread | bet365 | Las Vegas Raiders | 6.5 | 0.714 | 0.513 |
| spread | open (ref) | Las Vegas Raiders | 1.5 | 0.577 | 0.5 |
| spread | betrivers | Las Vegas Raiders | 6.0 | 0.685 | 0.5075 |
| spread | betmgm | Las Vegas Raiders | 6.0 | 0.685 | 0.4923 |
| spread | williamhill_us | Las Vegas Raiders | 6.0 | 0.685 | 0.4989 |
| total | fanduel | Over | 37.5 | 0.735 | 0.4896 |
| total | pinnacle (ref) | Over | 37.0 | 0.735 | 0.5 |
| total | consensus (ref) | Over | 37.5 | 0.735 | 0.4856 |
| total | draftkings | Over | 37.5 | 0.735 | 0.4826 |
| total | bet365 | Over | 37.5 | 0.735 | 0.487 |
| total | open (ref) | Over | 39.5 | 0.695 | 0.5 |
| total | betrivers | Over | 37.0 | 0.735 | 0.5075 |
| total | betmgm | Over | 37.0 | 0.735 | 0.5022 |
| total | williamhill_us | Over | 37.0 | 0.735 | 0.5054 |
| moneyline | fanduel | Las Vegas Raiders |  | 0.553 | 0.3053 |
| moneyline | pinnacle (ref) | Las Vegas Raiders |  | 0.553 | 0.2895 |
| moneyline | consensus (ref) | Las Vegas Raiders |  | 0.553 | 0.3001 |
| moneyline | draftkings | Las Vegas Raiders |  | 0.553 | 0.3022 |
| moneyline | betrivers | Las Vegas Raiders |  | 0.553 | 0.3146 |
| moneyline | betmgm | Las Vegas Raiders |  | 0.553 | 0.2988 |
| moneyline | bet365 | Las Vegas Raiders |  | 0.553 | 0.2988 |
| moneyline | williamhill_us | Las Vegas Raiders |  | 0.553 | 0.3042 |

Market divergence: {'max_abs_moneyline_gap': 0.2632491253012291, 'flag': 'LARGE_DIVERGENCE_TREAT_AS_MODEL_ERROR_UNTIL_SHOWN_OTHERWISE'}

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
