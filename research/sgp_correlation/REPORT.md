# SGP correlation logic and parlay payout study (research only, shadow, not validated)

Branch `research/sgp-correlation-20261211` (cut from main `460deb8d`). Refs NFL-105 (Slip Construction Auditor & Tailored Slip Builder). Built Dec 11, 2026 ~1:45 PM ET.
Supports the auditor/generator that another worker is building on `research/slip-auditor-20261211` (`slip_construction/`); nothing here touches that branch or folder.
Shadow only: no model weights or formulas changed, `projection_ready` untouched, `pregame/` untouched, nothing wired into any production path, no paid API pulls, no workflows/secrets touched.
Every stat has n. Our own numbers come from files in this repo or on the box (paths below); public-research claims are labeled **[PUBLIC]** with URL and pull time (`data/public_sources.json`). My own reasoning is labeled **[PROPOSAL]**. Missing is "unknown", never zero.

## 0. Headlines

1. **Passing yards are banned as legs, so the best-known SGP pair (QB pass yds x WR1 rec yds, lift 1.31, n=3,059, positive in 8/8 seasons) is not available.** Without the QB leg, two receivers on the same team show **no** correlation (R1 x R2 rec yds lift 1.01 [0.97, 1.05], n=3,237). Stacking WR1+WR2 earns no correlation credit; their link runs through the QB and the game total.
2. **Legal positive links that are stable:** RB1 rush yds x team win 1.23 [1.20, 1.27] (n=3,468); R1 rec yds x game total over 1.13 [1.09, 1.17]; R1 rec yds x team pass attempts 1.21; QB 2+ pass TD x R1 anytime TD 1.50 (TD market). **Same-player stacks are the strongest but are one bet priced twice** (R1 rec yds x receptions 1.75, n=3,603).
3. **Two assumptions in the brief did not hold in our data:** RB1 rush over x the **opposing** team's pass volume is slightly **positive** (1.07 [1.03, 1.11]); the negative link is RB1 rush over x **his own** team's pass attempts (0.79 [0.76, 0.83], 8/8 seasons). And two same-team WRs do not compete (1.01).
4. **Correlation is stronger in the tails.** QB x R1 lift rises from 1.12 (floor legs) to 1.31 (median) to 1.64 (ceiling legs). Alt-line "reach" legs are where shared failure and book repricing are largest; conservative floors carry little correlation.
5. **Pairwise lifts cannot be multiplied, but a Gaussian copula built from pairwise latent correlations reproduced 8 observed 3-leg joints within -3.8% to +2.3% (in-sample).** So a pairwise matrix plus a copula is a workable joint estimator when no shared-state draws exist.
6. **We have no joint draws.** sim_v6 simulates each leg alone (own RNG stream, own margin draw) and discards the draws; only quantiles and rung probabilities are saved. The possession-engine joint path (`slips/joint.py`) exists but its Wk 4-9 backtest did **not** beat independence (QB1+WR1: realized 19.0% vs sim joint 33.5%, n=142).
7. **Our settled tickets cannot answer hit-rate-by-leg-count for 1-4 legs:** of 58 priced settled NFL tickets, 56 have 5+ legs (the 3-leg and 4-leg buckets have one ticket each; 1-2 legs: none). Model-built backtest slips (not priced) give 2-leg 24.95% (n=986) vs 3-leg 11.97% (n=142).
8. **Realized vs price-implied:** 6 wins in 58 priced settled tickets vs 2.65 implied by the quoted prices, with cash ROI swinging from -75% (Oct 12-Nov 2, n=28, 1 win) to +216% (Nov 30, n=7, 3 wins). That is variance, not an edge: overall -6.5% on 61 tickets / $1,270 staked.
9. **Public data [PUBLIC]:** regulators show parlay hold of 17-20% (NJ 19.2%, MD 20.2%, IL 17.0%) vs 5-6% on other bets; Nevada 30.97% since 1984; Mississippi parlay cards 27.3%. **Hold by leg count is not published**; per-leg arithmetic at -110 is 8.9% (2 legs), 13.0% (3), 17.0% (4), 24.4% (6).
10. **Biggest data gap:** no archive of (single-leg prices, SGP quote) pairs at the same timestamp, so we cannot yet measure the book's correlation tax or margin on our own slips.

## 1. Correlation logic

### 1.1 Method (`empirical_corr.py` -> `data/empirical_pairs.json`)
- Source: nflverse play-by-play already in the repo, `data/historical/nflverse/pbp_{2018..2023,2025}.parquet` + `pbp_2026_w1_13_pulled_20261208T1827ET.parquet`; close lines from `games.csv` (sha256 prefix e3ae30fef05c15c6). 2,018 games, 4,004 team-games with roles. **2024 pbp is not on the box** (free; see section 3).
- Walk-forward roles: QB1 / R1 / R2 / RB1 are picked from trailing 8-game usage **before** the game. A leg hits when the player beats his own **trailing** 8-game quantile (median tier > median; floor tier >= 25th pct; ceiling tier > 75th pct); needs >= 4 prior games. A named role player with no credited play is void and dropped.
- lift = P(A and B) / (P(A) P(B)); 1.00 = independent. 95% CI = game-level bootstrap, 2,000 draws, seed 20261211. "seasons>1" counts seasons (n>=30) where the lift exceeded 1.
- **Caveat:** thresholds are the player's own trailing quantiles, not sportsbook lines (no historical prop-line archive here). Treat as direction and rough size, not a multiplier at a book's number.
- Method check, pairing an event with an event from a **different** game in the same week (must be ~1.00):
- QB1 pass yds x R1 rec yds, different games: lift 1.04 [1.00, 1.08], n=3,018
- RB1 rush yds x team win, different games: lift 0.98 [0.94, 1.01], n=3,476
- R1 rec yds x total over, different games: lift 0.97 [0.94, 1.01], n=3,579
  (The first sits at the edge of its interval; read QB x R1 lifts below ~1.05 as null.)
- Cross-check **[PUBLIC]**: ET Parlays (2022-2025, 1,087 games, vs season median) reports QB pass x WR1 rec 1.352 [1.298, 1.414], QB pass x RB1 rush 0.921, WR1 x WR2 0.997, RB1 x opposing RB1 0.855, RB1 TD x WR1 TD 0.994, QB 2+ TD x WR1 TD 1.522. Ours agree in sign and size (1.31, 0.91, 1.01, 0.91, 1.04, 1.50). https://www.etparlays.com/nfl-prop-correlation-index, measured 2026-08-20.

### 1.2 Same team
| Pair (A x B, both hit) | n team-games | P(A) / P(B) | lift [95% CI] | seasons with lift>1 | phi |
|---|---|---|---|---|---|
| QB1 pass yds x R1 rec yds | 3,059 | 0.51 / 0.46 | **1.31** [1.28, 1.36] | 8/8 | +0.30 |
| QB1 pass yds x R2 rec yds | 2,962 | 0.50 / 0.47 | **1.26** [1.22, 1.29] | 8/8 | +0.24 |
| QB1 pass yds x R1 receptions | 3,059 | 0.51 / 0.40 | **1.29** [1.25, 1.33] | 8/8 | +0.24 |
| QB1 pass yds x RB1 rush yds | 2,957 | 0.51 / 0.47 | **0.91** [0.87, 0.95] | 1/8 | -0.08 |
| R1 rec yds x R2 rec yds | 3,237 | 0.45 / 0.47 | **1.01** [0.97, 1.05] | 4/8 | +0.01 |
| R1 rec yds x RB1 rush yds | 3,234 | 0.46 / 0.47 | **0.97** [0.94, 1.01] | 4/8 | -0.02 |
| R1 rec yds x R1 receptions (same player) | 3,603 | 0.45 / 0.40 | **1.75** [1.69, 1.80] | 8/8 | +0.55 |
| RB1 rush yds x team pass attempts (>trailing median) | 3,448 | 0.47 / 0.49 | **0.79** [0.76, 0.83] | 0/8 | -0.19 |
| RB1 rush yds x team rush attempts (>trailing median) | 3,448 | 0.47 / 0.49 | **1.38** [1.34, 1.41] | 8/8 | +0.35 |
| QB1 pass yds x team pass attempts | 3,251 | 0.50 / 0.50 | **1.38** [1.34, 1.42] | 8/8 | +0.38 |
| QB1 2+ pass TD x R1 anytime TD | 3,059 | 0.47 / 0.35 | **1.50** [1.45, 1.56] | 8/8 | +0.35 |
| RB1 anytime TD x R1 anytime TD | 3,234 | 0.43 / 0.34 | **1.04** [0.98, 1.09] | 6/8 | +0.02 |
| R1 rec yds x team pass attempts (>trailing median) | 3,568 | 0.45 / 0.49 | **1.21** [1.17, 1.25] | 8/8 | +0.19 |
| R2 rec yds x team pass attempts (>trailing median) | 3,462 | 0.47 / 0.49 | **1.17** [1.13, 1.21] | 8/8 | +0.16 |
| R1 rec yds x R1 anytime TD (same player) | 3,603 | 0.45 / 0.34 | **1.35** [1.30, 1.40] | 8/8 | +0.23 |
| RB1 rush yds x RB1 anytime TD (same player) | 3,481 | 0.47 / 0.43 | **1.29** [1.25, 1.34] | 8/8 | +0.24 |

### 1.3 Game script and result legs (close lines from games.csv)
| Pair (A x B, both hit) | n team-games | P(A) / P(B) | lift [95% CI] | seasons with lift>1 | phi |
|---|---|---|---|---|---|
| RB1 rush yds x team win | 3,468 | 0.47 / 0.50 | **1.23** [1.20, 1.27] | 8/8 | +0.22 |
| RB1 rush yds x team covers | 3,420 | 0.47 / 0.51 | **1.21** [1.17, 1.25] | 8/8 | +0.20 |
| QB1 pass yds x team win | 3,271 | 0.50 / 0.52 | **1.02** [0.99, 1.05] | 4/8 | +0.02 |
| R1 rec yds x team win | 3,591 | 0.45 / 0.51 | **1.04** [1.00, 1.07] | 6/8 | +0.04 |
| RB1 anytime TD x team win | 3,468 | 0.43 / 0.50 | **1.26** [1.23, 1.30] | 8/8 | +0.23 |
| RB1 rush yds x game total over (close) | 3,451 | 0.47 / 0.49 | **1.05** [1.01, 1.08] | 7/8 | +0.04 |
| RB1 rush yds x game total under (close) | 3,451 | 0.47 / 0.51 | **0.96** [0.92, 0.99] | 1/8 | -0.04 |
| R1 rec yds x game total over (close) | 3,573 | 0.45 / 0.48 | **1.13** [1.10, 1.17] | 8/8 | +0.12 |
| R1 rec yds x game total under (close) | 3,573 | 0.45 / 0.52 | **0.88** [0.84, 0.91] | 0/8 | -0.12 |
| QB1 pass yds x game total over (close) | 3,249 | 0.50 / 0.48 | **1.24** [1.20, 1.27] | 8/8 | +0.23 |
| RB1 rush yds x team win, team favored 3+ | 1,362 | 0.51 / 0.70 | **1.12** [1.08, 1.15] | 8/8 | +0.18 |
| RB1 rush yds x team win, team underdog 3+ | 1,325 | 0.44 / 0.30 | **1.33** [1.24, 1.43] | 8/8 | +0.19 |
| R1 rec yds x team win, team favored 3+ | 1,426 | 0.47 / 0.70 | **1.02** [0.98, 1.05] | 4/8 | +0.02 |
| R1 rec yds x team win, team underdog 3+ | 1,356 | 0.43 / 0.31 | **1.08** [0.98, 1.17] | 6/8 | +0.04 |

### 1.4 Opposing players
| Pair (A x B, both hit) | n team-games | P(A) / P(B) | lift [95% CI] | seasons with lift>1 | phi |
|---|---|---|---|---|---|
| RB1 rush yds x opp RB1 rush yds | 3,110 | 0.48 / 0.48 | **0.91** [0.85, 0.96] | 1/8 | -0.08 |
| RB1 rush yds x opp QB1 pass yds | 2,933 | 0.47 / 0.51 | **0.99** [0.96, 1.03] | 4/8 | -0.01 |
| RB1 rush yds x opp team pass attempts | 3,424 | 0.47 / 0.49 | **1.07** [1.03, 1.11] | 7/8 | +0.06 |
| QB1 pass yds x opp QB1 pass yds | 2,762 | 0.51 / 0.51 | **1.05** [1.00, 1.10] | 5/8 | +0.05 |
| R1 rec yds x opp R1 rec yds | 3,292 | 0.46 / 0.46 | **1.01** [0.96, 1.07] | 6/8 | +0.01 |
| QB1 pass yds x opp RB1 rush yds | 2,933 | 0.51 / 0.47 | **0.99** [0.96, 1.03] | 4/8 | -0.01 |

### 1.5 Cushion tiers: correlation grows toward the tails for positive pairs
| Pair at cushion tier | n | P(A) / P(B) | lift [95% CI] | seasons>1 | phi |
|---|---|---|---|---|---|
| QB1 x R1 rec/pass/rush yds at floor | 3,032 | 0.70 / 0.67 | **1.12** [1.10, 1.14] | 8/8 | +0.26 |
| QB1 x R1 rec/pass/rush yds at med | 3,059 | 0.51 / 0.46 | **1.31** [1.28, 1.35] | 8/8 | +0.30 |
| QB1 x R1 rec/pass/rush yds at ceil | 3,059 | 0.32 / 0.28 | **1.64** [1.55, 1.74] | 8/8 | +0.27 |
| R1 x R2 rec/pass/rush yds at floor | 3,220 | 0.66 / 0.67 | **1.00** [0.98, 1.02] | 5/8 | +0.00 |
| R1 x R2 rec/pass/rush yds at med | 3,237 | 0.45 / 0.47 | **1.01** [0.97, 1.05] | 4/8 | +0.01 |
| R1 x R2 rec/pass/rush yds at ceil | 3,237 | 0.27 / 0.28 | **0.97** [0.88, 1.05] | 4/8 | -0.01 |
| QB1 x RB1 rec/pass/rush yds at floor | 2,921 | 0.69 / 0.68 | **0.98** [0.96, 1.00] | 1/8 | -0.04 |
| QB1 x RB1 rec/pass/rush yds at med | 2,957 | 0.51 / 0.47 | **0.91** [0.88, 0.95] | 1/8 | -0.08 |
| QB1 x RB1 rec/pass/rush yds at ceil | 2,957 | 0.31 / 0.29 | **0.81** [0.72, 0.90] | 1/8 | -0.08 |
| RB1 rush yds x team win at floor | 3,452 | 0.68 / 0.51 | **1.14** [1.12, 1.16] | 8/8 | +0.21 |
| RB1 rush yds x team win at median | 3,468 | 0.47 / 0.50 | **1.23** [1.20, 1.27] | 8/8 | +0.22 |
| RB1 rush yds x team win at ceiling | 3,468 | 0.29 / 0.50 | **1.29** [1.24, 1.34] | 8/8 | +0.18 |
| R1 rec yds x R1 receptions both at floor | 3,600 | 0.66 / 0.69 | **1.28** [1.25, 1.30] | 8/8 | +0.57 |

### 1.6 Script dependence of single legs (pre-game spread, team perspective)
| Team pre-game spread | team-games | RB1 rush yds over own median | R1 rec yds over own median | team pass att over median | team rush att over median |
|---|---|---|---|---|---|
| fav 6+ | 778 | 0.52 (n=680) | 0.45 (n=718) | 0.46 (n=754) | 0.55 (n=754) |
| fav 3-5.5 | 785 | 0.50 (n=687) | 0.49 (n=712) | 0.49 (n=759) | 0.53 (n=759) |
| pick-ish (<3) | 897 | 0.47 (n=784) | 0.48 (n=812) | 0.49 (n=870) | 0.49 (n=870) |
| dog 3-5.5 | 774 | 0.43 (n=679) | 0.45 (n=695) | 0.52 (n=748) | 0.44 (n=748) |
| dog 6+ | 770 | 0.45 (n=651) | 0.40 (n=666) | 0.48 (n=745) | 0.44 (n=745) |

### 1.7 Three-leg sets and the copula check
| 3-leg set (all hit) | n | P(joint) | P if independent | lift [95% CI] |
|---|---|---|---|---|
| QB1 pass yds x R1 rec yds x R2 rec yds (same team, median) | 2,766 | 0.173 | 0.108 | **1.59** [1.50, 1.68] |
| QB1 pass yds x R1 rec yds x game total over (close) | 3,031 | 0.186 | 0.113 | **1.65** [1.55, 1.74] |
| R1 rec yds x opp R1 rec yds x game total over (close) | 3,266 | 0.132 | 0.100 | **1.32** [1.20, 1.45] |
| RB1 rush yds x team win x game total under (close) | 3,440 | 0.149 | 0.122 | **1.23** [1.17, 1.29] |
| QB1 pass yds x R1 rec yds x RB1 rush yds (same team) | 2,772 | 0.131 | 0.111 | **1.18** [1.10, 1.27] |
| R1 rec yds x R1 receptions x QB1 pass yds (same player + QB) | 3,059 | 0.232 | 0.095 | **2.46** [2.33, 2.60] |
| R1 rec yds x R2 rec yds x game total over (close) | 3,208 | 0.132 | 0.102 | **1.29** [1.21, 1.38] |
| R1 rec yds x team pass attempts x game total over (close) | 3,539 | 0.152 | 0.106 | **1.43** [1.35, 1.51] |
| RB1 rush yds x team win x RB1 anytime TD (same player + result) | 3,468 | 0.187 | 0.102 | **1.84** [1.75, 1.93] |
| RB1 rush yds x team win x R1 rec yds (same team, floor tier) | 3,207 | 0.264 | 0.231 | **1.14** [1.10, 1.19] |

Copula check (`validate_copula.py`, in-sample): pairwise latent correlations from each pair's own (P(A), P(B), P(AB)), then a Gaussian copula for the triple.
| 3-leg set | n | observed lift | copula (pairwise tetrachoric) lift | error vs observed joint |
|---|---|---|---|---|
| QB1 pass yds x R1 rec yds x R2 rec yds | 2,766 | 1.59 | 1.58 | -1.0% |
| QB1 pass yds x R1 rec yds x game total over | 3,031 | 1.65 | 1.68 | +2.3% |
| R1 rec yds x R2 rec yds x game total over | 3,208 | 1.29 | 1.26 | -2.9% |
| R1 rec yds x team pass attempts x game total over | 3,539 | 1.43 | 1.43 | -0.3% |
| RB1 rush yds x team win x game total under | 3,440 | 1.23 | 1.18 | -3.8% |
| RB1 rush yds x team win x RB1 anytime TD | 3,468 | 1.84 | 1.80 | -1.9% |
| R1 rec yds x R1 receptions x QB1 pass yds | 3,059 | 2.46 | 2.41 | -1.9% |
| RB1 rush yds x team win x R1 rec yds (floor) | 3,207 | 1.14 | 1.14 | -0.1% |
Read: chaining works only through a joint model. Never multiply pairwise lifts (e.g. 1.31 x 1.26 x 1.01 would give 1.67 vs observed 1.59; for sets with conflicting signs the error is larger). **[PUBLIC]** the same warning appears at https://thewagertheorem.com/how-sportsbooks-price-same-game-parlays/ (updated 2026-11-25).

### 1.8 The brief's assumptions vs our data
| Assumption | Finding | Verdict |
|---|---|---|
| QB pass yds with his WR1 rec yds positive | 1.31 [1.28, 1.36], 8/8 seasons; but QB pass yds leg is banned | true, unusable as a leg; use as a signal for the receiver's script only |
| RB rush yds with team ML / favored lead script positive | RB1 x win 1.23; x cover 1.21. Stronger when the team is an underdog (1.33 [1.24, 1.43]) than when favored 3+ (1.12) | true |
| Game total over with both teams' receivers | R1 x total over 1.13; R1 x opposing R1 alone 1.01; R1 x opp R1 x total over 1.32 [1.20, 1.45] | true only through the total; the total-over leg needs its own edge |
| RB rush over vs the opposing team's pass volume negative | **1.07 [1.03, 1.11], positive**, 7/8 seasons >1 (the opponent passes more when trailing a rushing team) | **not supported** |
| RB rush over vs his own team's pass volume | 0.79 [0.76, 0.83], 8/8 seasons <1 | strongest negative |
| Trailing-script RB negative | RB1 rush-over rate 0.51 (fav 6+) to 0.43-0.45 (dogs 3+); RB1 x team win positive | true |
| Two WRs on the same team compete for targets (negative) | 1.01 [0.97, 1.05] at median; 1.00 at floor; 0.97 at ceiling | **not supported** (no relationship) |
| Opposing RBs both over negative | 0.91 [0.85, 0.96], 7/8 seasons <1 (public ET: 0.855) | true, mild |
| Opposing QBs / WR1s together in a shootout | QB x opp QB 1.05 [1.00, 1.10] (flips by season publicly); R1 x opp R1 1.01 | no relationship; high totals do not add correlation (public: weakens it) |

### 1.9 How sportsbooks price correlation **[PUBLIC]**
- Same-game legs are not multiplied. Fanatics' house rules (filed with the Massachusetts Gaming Commission) say SGP prices can differ from multiplied odds because outcomes are related. The page lists the public frameworks (empirical joint frequencies, game simulation, conditional models, copulas, trader overlays and limits) and says operators can **reprice, reject or cap** combinations, with margin applied **after** the correlation adjustment (https://thewagertheorem.com/how-sportsbooks-price-same-game-parlays/, updated 2026-11-25). The books' actual models are not disclosed.
- Illustrative tax: three -110 legs multiply to about +596; the same three in an SGP often quote about +350 to +400 (ET Parlays, no sample size, https://www.etparlays.com/learn/sgp-tax-explained, updated 2026-07). The page claims an effective SGP hold of 15-25%; that is an unsourced claim, not a regulator figure. **We cannot split fair correlation repricing from margin without same-timestamp leg and SGP prices (data gap).**
- Negative correlation is not free value: books may reprice, reject or cap it (same source).
- Flutter told the SEC that SGP penetration helped lift FanDuel's US structural margin to 14.2% in 2025 (via https://gamblingrelatedharm.org/explainers/same-game-parlays/, v1 2026-10-14).
- Book shopping matters more as legs rise: ET priced 20,000 two-leg NFL parlays (weeks 7-9, 2026) and found the best of five books paid a median 7.8% more than the middle book and 18% more than the worst; at 4 legs, 27.5% more than the worst; one book had the best price on every leg of a 4-leg slip only 5.1% of the time (https://www.etparlays.com/learn/same-parlay-different-payout-sportsbooks, updated 2026-11). Those slips used legs from different games, so this is leg-price dispersion, not SGP tax.

### 1.10 Where over- and under-correlation hurt (our evidence plus reasoning)
- **Over-correlation = one point of failure.** Same-player stacks (R1 rec yds x receptions 1.75, R1 yds x anytime TD 1.35, RB1 rush yds x anytime TD 1.29) and chained tail legs behave like one bet priced as several: when the player gets hurt, is game-scripted out, or the QB is replaced, every leg dies together. Our Oct 15 TNF slips put JSN on all 9 tickets (his volume legs hit; every TD leg and SEA side leg missed) (`nfl-sim/bets/bet_log.md`). [PROPOSAL] cap correlation instead of seeking it.
- **Model-side over-correlation**: the sim joint produced QB1+WR1 lift 1.37 (p_joint 0.335) but realized lift was 1.19 [0.93, 1.44] and the hit rate 0.190 (n=142, wk 4-9 backtest, `slips/README.md`; recomputed from `calibration/outputs/slip_joint_validation_wk04_09_n2000_slips.csv`). Overstating correlation overstates joint probability, so slips look +EV when they are not.
- **Under-correlation = independent legs priced as an SGP.** Pairs at lift ~1.0 (WR1 x WR2, RB1 x WR1 yards, QB x opposing QB, WR1 x opposing WR1) gain nothing from being in one game, yet an SGP builder still applies its shave [PUBLIC claim, not measured by us]. For those, prefer separate tickets or a different book.
- **Negatively correlated pairs** (RB over x own pass attempts over 0.79; WR over x total under 0.88) have a joint probability below the independent product. A book that prices them near independent is overcharging relative to the true joint, so they should be **excluded**, not hunted.

### 1.11 When to combine vs keep separate
- Combine only when (a) each leg has its own edge at its own price, (b) the pair's empirical lift is >= 1.10 with the CI above 1.00, and (c) the joint estimate, after the correlation tax and estimation haircut, still clears the edge bar (section 4).
- Keep separate: lift CI spans 1.00 (no benefit), lift < 1.00 (conflict), same-player stacks (redundant), any leg with p < 0.55 (filler), any leg whose edge depends on a different script than the other legs'.

## 2. Historical payouts

### 2.1 Data used (frozen copies in `data/inputs/` with sha256 and row counts in `MANIFEST.json`)
- NFL tickets (Rico's own, FanDuel/PrizePicks/DraftKings): `rico_slips/data/history_board_tickets.csv` (Sep 25-Oct 5), `/workspace/nfl-sim/bets/pnl_ledger.csv` (Oct 12-Nov 2), `history_tickets.csv` (Nov 30 only; Oct 26-Nov 2 rows are already in the ledger, so excluded to avoid double count), `slips_2026-12-06.csv`. 76 NFL tickets, 61 loss / 6 win / 4 cash-out / 3 partial PrizePicks payout / 2 open-or-other. Bonus-bet tickets count toward hit rate but not toward cash ROI.
- Legs: `/workspace/bet-log.csv` NFL rows (330 leg rows, 45 tickets; 304 settled hit/miss legs).
- Model-built same-game slips (Wk 4-9, BACKTEST, median thresholds, no prices): `calibration/outputs/slip_joint_validation_wk04_09_n2000_slips.csv` (1,128 graded).
- NBA (cross-sport structure only): GhostPapii21/nba-simulation-model `paper/holdout_recal_1122/tracker.csv` @ origin/main cd2f336 (26 settled slips, pulled Dec 11). These are multi-game slips at real prices, **not SGPs**.
- Not found / empty: `grading/bets/LEDGER.csv` has a header and no rows; `nfl-runs/*` and `nfl-database/runs/*` hold slip drafts and vet notes, not settled priced tickets beyond the above.

### 2.2 Rico's NFL tickets by leg count (settled win/loss only)
| Legs | settled n | wins | hit rate | priced n | median payout (x stake) | geo-mean per-leg payout | wins implied by price | cash ROI (n) |
|---|---|---|---|---|---|---|---|---|
| 1 | 0 | - | unknown | - | - | - | - | - |
| 2 | 0 | - | unknown | - | - | - | - | - |
| 3 | 1 | 1 | 100.0% | 1 | 12.9 | 2.345 | 0.08 | +1190% (1) |
| 4 | 1 | 0 | 0.0% | 1 | 43.1 | 2.562 | 0.02 | -100% (1) |
| 5-6 | 19 | 1 | 5.3% | 18 | 25.2 | 1.742 | 1.11 | -3% (15) |
| 7-9 | 19 | 3 | 15.8% | 17 | 27.8 | 1.65 | 0.6 | +53% (19) |
| 10-12 | 18 | 1 | 5.6% | 16 | 27.4 | 1.422 | 0.71 | -40% (18) |
| 13+ | 5 | 0 | 0.0% | 5 | 29.2 | 1.279 | 0.13 | -100% (5) |

- Payout x stake from the quoted American odds (boosted prices as quoted); PrizePicks multipliers used as is. Wins and ROI only on tickets with known stake and return; PrizePicks partial payouts (3) and cash-outs (4) are excluded from hit rate.
- **No 1-2 leg tickets, one 3-leg, one 4-leg.** Per-leg payout is not monotone in leg count (geo-mean per-leg payout falls from ~1.74 at 5-6 legs to ~1.42 at 10-12 and ~1.28 at 13+): the extra legs are short-priced floor legs, so they add little payout while multiplying failure points. Median payout is flat (25-29x) from 5 legs to 13+.
- n<10 buckets are too small to read; 5-6, 7-9, 10-12 have n=19, 19, 18 and 1, 3, 1 wins: also too small to rank.

Cash ROI by source window (wins make this unusable as evidence; tickets with known stake and return only):
| Source window | dates | tickets | wins | stake $ | returned $ | ROI |
|---|---|---|---|---|---|---|
| board_tickets | 2026-09-25 to 2026-10-05 | 24 | 2 | 370.64 | 433.49 | +17% |
| dec6_screens | 2026-12-06 to 2026-12-06 | 2 | 0 | 20.0 | 0.0 | -100% |
| history_tickets | 2026-11-30 to 2026-11-30 | 7 | 3 | 183.0 | 577.49 | +216% |
| pnl_ledger | 2026-10-12 to 2026-11-02 | 28 | 1 | 696.81 | 177.0 | -75% |
Overall: 61 tickets, $1,270.45 staked, $1,187.98 returned, ROI -6.5%. The nfl-sim ledger alone (30 cash tickets, Oct 12-Nov 2) is -$534.75 on $737.56 staked.

**Realized vs implied:** 58 priced settled tickets, 6 wins, 2.65 wins implied by the quoted prices (mean implied p 4.6%). With 6 wins the 95% range is wide, and boosts/promos inflate the quoted payouts, so read this as "no sign the prices were wrong", not "an edge".

### 2.3 Leg level (NFL, bet-log.csv): where legs die
- 206 hit / 98 miss = **67.8%** of settled legs, across 45 tickets (36 fully graded).
| Leg type | hit | miss | n | hit rate |
|---|---|---|---|---|
| game_side_total | 12 | 6 | 18 | 67% |
| other | 5 | 2 | 7 | 71% |
| pass | 7 | 4 | 11 | 64% |
| rec_yds | 77 | 19 | 96 | 80% |
| receptions | 55 | 27 | 82 | 67% |
| rush_rec_yds | 23 | 7 | 30 | 77% |
| rush_yds | 15 | 18 | 33 | 46% |
| td | 12 | 15 | 27 | 44% |

| Ticket size | tickets (fully graded) | won | mean share of legs hit | exactly 1 miss | 2 misses | 3+ misses | expected wins if legs independent at pooled rate |
|---|---|---|---|---|---|---|---|
| 2 | 2 | 0 | 75% | 1 | 0 | 0 | 0.92 |
| 4 | 5 | 1 | 65% | 2 | 1 | 1 | 1.05 |
| 5-6 | 9 | 0 | 58% | 2 | 4 | 3 | 0.96 |
| 7-9 | 13 | 2 | 62% | 1 | 1 | 9 | 0.7 |
| 10-12 | 7 | 1 | 79% | 1 | 1 | 4 | 0.12 |
- 3+ misses on 16 of 29 fully graded tickets of 5+ legs. Most losses are **not** one fragile leg: lifting one leg would not have saved them. The expected wins at the pooled leg rate (3.75 across all sizes) match the 4 actual wins, so tickets behave roughly like independent legs at the pooled rate (circular: the pooled rate comes from the same tickets).
- Rush yds (45%, n=33) and TD legs (44%, n=27) are the filler that kills tickets; receiving-yards legs hit 80% (n=96).

### 2.4 Model-built same-game slips, Wk 4-9 (BACKTEST on seen weeks, not a holdout, no prices)
| Family (same game) | legs | n | realized hit | mean sim joint p | mean independent p |
|---|---|---|---|---|---|
| G2_total_x_side | 2 | 340 | 25.0% | 0.247 | 0.247 |
| S2_qb_teampts | 2 | 154 | 29.9% | 0.319 | 0.230 |
| S2_qb_wr1 | 2 | 142 | 19.0% | 0.335 | 0.245 |
| S2_rb_qb | 2 | 133 | 21.1% | 0.245 | 0.244 |
| S2_rb_win | 2 | 150 | 28.7% | 0.279 | 0.249 |
| X2_qb_qb | 2 | 67 | 25.4% | 0.226 | 0.247 |
| S3_qb_wr1_over | 3 | 142 | 12.0% | 0.202 | 0.122 |
All 2-leg: 24.95% hit (n=986) vs mean sim joint 27.4% vs independent 24.4%. All 3-leg: 11.97% (n=142) vs sim joint 20.2% vs independent 12.2%. Hit rate roughly halves from 2 to 3 legs, tracking the independent product; the sim's correlation credit did not appear in results (README: joint beat independence in no family on Brier).

### 2.5 NBA slips at real prices (not SGP, labeled NBA)
| Group | legs | settled slips | wins | hit rate | mean payout x | mean real-price break-even |
|---|---|---|---|---|---|---|
| all | 2 | 12 | 8 | 67% | 3.123 | 32.1% |
| all | 3 | 14 | 4 | 29% | 5.012 | 20.7% |
| holdout | 2 | 9 | 6 | 67% | 3.158 | 31.8% |
| holdout | 3 | 10 | 4 | 40% | 5.096 | 20.6% |
| retro | 2 | 3 | 2 | 67% | 3.018 | 33.2% |
| retro | 3 | 4 | 0 | 0% | 4.803 | 20.9% |
Small n; 2-leg 8/12, 3-leg 4/14 settled. 2-leg hit 66.7% vs 32.1% mean break-even; 3-leg 28.6% vs 20.7%. Cross-sport structure only.

### 2.6 Public parlay hold **[PUBLIC]** (secondary pages; I did not open the regulator files)
| Jurisdiction / period | Parlay hold | Other bets | Primary the page cites |
|---|---|---|---|
| New Jersey, events completed 2025 | 19.2% ($3.94B, 32.2% of handle) | football 5.2%, basketball 3.8%, baseball 4.3% | NJ DGE Dec 2025 report |
| Maryland, FY Jul 2025-Jun 2026 | 20.2% ($2.67B, 38.6% of handle) | 6.0% | Maryland Lottery & Gaming |
| Maryland, 12 months to Sep 2026 | 19.0% | 6.3% | state files, computed by gamblingrelatedharm.org |
| Illinois FY2025 | 17.0% | about 5% (page text truncated) | IL COGFA / Gaming Board |
| Mississippi Jul 2025-Jun 2026 | 27.3% (parlay cards) | 9.6% football | MS Gaming Commission via Community News |
| Nevada since 1984 | 30.97% | 5.6% | UNLV via Covers (Feb 2022) |
Sources: https://gamblingcore.com/betting-education/how-much-sportsbooks-keep/ (2026-11-04), https://gamblingrelatedharm.org/explainers/same-game-parlays/ (2026-10-14), https://www.deucescracked.com/blog/parlay-math-hold-by-leg-count-state-data (2026-10-12); pulled Dec 11, 2026 ~1:35 PM ET. **Hold by leg count: not published (unknown).** Regulators do not split SGP from other parlays in what I found (unknown).

Arithmetic only (our computation, every leg a true 50% at -110):
| Legs | payout x stake | American | hold if each leg is a true 50% | break-even ticket hit rate |
|---|---|---|---|---|
| 1 | 1.909 | +91 | 4.5% | 52.4% |
| 2 | 3.645 | +264 | 8.9% | 27.4% |
| 3 | 6.958 | +596 | 13.0% | 14.4% |
| 4 | 13.283 | +1228 | 17.0% | 7.5% |
| 5 | 25.359 | +2436 | 20.8% | 3.9% |
| 6 | 48.413 | +4741 | 24.4% | 2.1% |
| 7 | 92.424 | +9142 | 27.8% | 1.1% |
| 8 | 176.446 | +17545 | 31.1% | 0.6% |
Parlays are about a third of handle but about two-thirds of sportsbook win in NJ (65%) and MD (68%) per the same pages.

## 3. Data inventory for estimating correlations
| Need | Have | Where | Status |
|---|---|---|---|
| Player-game stats and plays | nflverse PBP 2018-2023, 2025, 2026 wk 1-13 | `data/historical/nflverse/pbp_*.parquet` (repo main) | in use; **2024 missing locally** |
| Positions, weekly player stats | stats_player_week 2024/2025/2026 | same folder | present, unused here (roles inferred from usage) |
| Close totals/spreads/moneylines | games.csv 1999-2026 | same folder | in use |
| Player-prop lines at the book | FanDuel/Pinnacle snapshots, 2026 only (git history, 121 commits) | `pregame/direct_lines/`; used by `rico_slips/prices.py` | exists, not yet joined here; no pre-2026 archive on box |
| sim_v6 joint draws | **No.** `Engine.sim()` draws N=100,000 per leg with its own RNG seed (md5 of player/market/mode) and its own margin draw, returns mean/median/p10/p90/rung probabilities only | `/workspace/nfl-runs/2026-12-10-TNF/work/sim_v6/engine/sim_v6.py` lines 69-121; output `nfl-database/runs/2026-12-11_wk14_breakout_board/sim_v6_out.json` | independent legs by construction: a product of rungs equals its joint |
| Joint per-trial draws | possession-engine v0 `player_samples` + `slips/joint.py` | `core/possession_engine_v0/`, `slips/` | exists; joint producer documented as synthetic-fixture only; Wk 4-9 backtest did not beat independence |
| Settled tickets with leg results | 76 NFL tickets, 304 settled legs | section 2.1 | per-leg prices mostly missing (bet-log: 271 of 497 rows have a text note, few real prices) |
| Same-timestamp leg prices + SGP quote | **Not stored.** Dec 6 screenshots give SGP block odds but only 8 single-leg prices; Oct 15 TNF slips #5 and #8 have all legs priced, but leg prices are the 7:30 PM close and the tickets were placed earlier or boosted, so the tax cannot be computed | `rico_slips/data/slips_2026-12-06.csv`, `nfl-sim/bets/leg_history.csv` | the top data gap |
| Free to pull | nflverse pbp 2024, player_stats 2024 (HEAD returned 200 on the nflverse release URLs at ~1:38 PM ET), rosters/injuries/ff_opportunity | https://github.com/nflverse/nflverse-data/releases | not pulled (not needed for this study) |
| Paid | Odds API historical props | n/a | not used (rule) |

## 4. Proposed generator rules **[PROPOSAL, spec only; thresholds are my reasoning, need Rico's OK]**
Machine-readable: `generator_rules.json`. Helper: `correlation.py` (pairwise lift/phi, Spearman matrix from game logs, tetrachoric rho, Gaussian copula joint, joint-from-shared-draws, edge calc, leg screen), tests in `tests/test_correlation.py` (10 pass). Shadow only: nothing imports it.

**4.1 Correlation estimate, in order of preference**
1. Shared-state simulation draws (one game state per trial for all legs), exact joint hit rate (`joint_from_draws`). Only if the legs truly share the draw index; if each leg has its own RNG (as sim_v6 does), the result equals the independent product, so reject.
2. Pairwise empirical latent correlation (tetrachoric from observed P(A), P(B), P(AB), table in 1.2-1.5) + Gaussian copula for 3 legs (validated -3.8% to +2.3% in-sample on 8 triples). Use the tier that matches the leg (floor/median/ceiling), min n >= 300 team-games per pair; fewer = unknown.
3. Unknown pair: treat as independent for probability and give **no** correlation credit; flag "correlation unknown".
Haircut: use the **lower CI bound** of any lift above 1.00 (never the point estimate) and **no credit** for lift below 1.00 (exclude those combinations instead). Reason: sim joint overstated QB1+WR1 (1.37 vs realized 1.19).

**4.2 Max correlation cap**
- No same-player stacks (rec yds + receptions, rush yds + TD, rec yds + TD): they are one bet.
- Any pair with lift > 1.60 (point estimate) is rejected; slip-level joint lift vs independent capped at 2.0. QB x R1 at the ceiling tier (1.64) and same-player stacks (1.75) fall outside.
- At most one leg per slip that depends on a single player's availability beyond the first (single point of failure).

**4.3 Preferred 3-leg SGP structures per game script (legal legs only: no passing yards)**
| Script (pre-game, from spread/total/model) | 3-leg structure | Empirical lift (n) | Notes |
|---|---|---|---|
| Favorite controls the game (spread <= -3, ground-heavy) | RB1 rush yds (floor tier) + team win/cover + R1 rec yds (floor tier) | 1.14 [1.10, 1.19] (3,207) joint 0.264 at floor tiers | RB x win is the whole link (1.23); R1 adds a floor-priced leg with its own edge |
| Low-total grind | RB1 rush yds + team win + game total under | 1.23 [1.17, 1.29] (3,440) joint 0.149 at median tier | total-under leg is a real edge only if the model has one; RB x total under alone is 0.96-1.05 |
| Pass-volume / shootout (high total) | R1 rec yds + R2 rec yds + game total over | 1.29 [1.21, 1.38] (3,208) | link is the total, not the receivers (R1 x R2 1.01); require a standalone edge on the total |
| Volume receiver | R1 rec yds + team pass attempts (over) + game total over (only where a pass-attempts market exists) | 1.43 [1.35, 1.51] (3,539) | check market exists at the book; else use the shootout structure |
| Ceiling SGP (small stake, labeled high variance) | RB1 rush yds + team win + RB1 anytime TD (lift measured at median tier) | 1.84 [1.75, 1.93] (3,468) | contains a same-player stack: allowed **only** in this tier, flagged single point of failure, stake-capped; or QB 2+ pass TD + R1 anytime TD (1.50) |
Singles and 2-leg pairs: use the highest-lift legal pair with CI above 1.10 (RB1 rush floor x team win; R1 rec yds x total over) or two uncorrelated legs placed as separate singles if both have standalone edge.

**4.4 Conflicting-leg exclusion (hard rules, evidence in 1.2-1.4)**
- RB1 rush over + own team pass attempts over (0.79) .
- RB1 rush over + opposing RB1 rush over (0.91).
- R1/WR rec yds over + game total under (0.88); RB1 rush over + total over is near independent (1.05), so total over is not a justification for an RB leg.
- QB pass yds over + RB1 rush over (0.91); also any pass-yards leg is banned outright.
- Underdog 3+ script: no RB1 rush ceiling legs unless paired with the underdog winning (1.33).
- Any leg whose script story contradicts another leg's story (the auditor's `game_script_conflict` bucket); rules above are the quantified ones.

**4.5 True joint vs the book's SGP price (per slip)**
1. Record, at the same pull time, every leg's single price (de-vigged) and the SGP quote from the same book.
2. Marginals p_i from the existing model, unchanged. Joint p_used = (independent product) x (lower-CI lift for positive pairs; copula for 3 legs, using lower-CI-implied rho). SE_total = max(copula MC SE, calibration error of the marginals); until a calibration number exists, use the observed overstatement: apply an extra 10% relative haircut to p_used on 3-leg slips (the Wk 4-9 backtest saw a 40% overstatement on QB1+WR1; 10% is a floor, not a fit).
3. EV = p_used x offered_decimal - 1; **qualify only if conservative EV >= the bar**: single 3%, pair 4%, 3-leg SGP 5%, ceiling 8% (more legs, more estimation error and more stacked margin; these bars are proposals).
4. Show the tax window: the price at which EV = 0 under independence vs under the joint. The book's SGP price must sit above the fair-joint price by the edge bar. Worked example (illustrative, floor-tier events, not real prices): independent p = 0.2305, joint p = 0.2635 for the favorite-script triple; with the lower-CI lift 1.10, p_used = 0.254; a 5% bar needs decimal >= 4.14 (+314). Under independence the fair price is +334; a book that shaves all the way to the joint (+280) leaves no edge.
5. Shop at every available book; pricing differences compound with legs (public, section 1.9).

**4.6 Slip tiers and caps** (labels per the spec in the brief): singles/2-leg floor pairs (full unit); correlated 3-leg SGP (max 0.5 unit); optional ceiling SGP (max 0.15 unit, labeled high-variance, own report row). Print per leg: projection vs line, p_leg, p_joint, rationale, why each excluded candidate was dropped (which rule). Legs with p < 0.55 never go in a 3-leg SGP (filler); floor legs need p >= 0.60.

## 5. Integration with the auditor and the learning loop **[PROPOSAL]**
- Add error buckets for correlation to the auditor's taxonomy, kept out of projection weights: `negative_correlation_conflict` (a screened pair above), `over_correlated_single_point_of_failure` (same-player stack or lift above cap), `independent_legs_in_sgp` (pair CI spans 1.00), `correlation_overstated` (p_joint above realized by a margin).
- Persist per slip: legs, tier, pair lifts used, p_independent, p_used, offered SGP and single prices with timestamps, result. These feed `slip_construction` lessons only, with walk-forward chronology (a lift table is re-estimated using games before the slip date; `empirical_corr.py` is already walk-forward within each game but its lift estimates pool all weeks, so a production version must refit as of each date).
- Re-evaluate the lift table each week; promote a rule only after it holds on weeks after it was written.

## 6. Data gaps and what needs Rico's approval
- **Gap:** same-timestamp single-leg prices and SGP quotes (needed to measure tax/margin). Fix: log them at slip build time (no cost) or backfill from `pregame/direct_lines` git history for 2026.
- **Gap:** 1-4 leg Rico tickets; no sample. Model-built backtests are the only 2-3 leg evidence and are unpriced.
- **Gap:** thresholds are trailing quantiles, not book lines (join 2026 `direct_lines` prop lines to re-measure lifts at real numbers, 2026 only).
- **Gap:** 2024 pbp (free) would add a season; sim joint draws do not exist for sim_v6.
- **Approvals needed:** (1) adopt the haircut, caps and edge bars in 4.1-4.6; (2) allow a shared-game-state joint variant of the sim (one margin/pace draw per trial across legs) as a shadow-only new output, which is a model change; (3) pull 2024 nflverse pbp; (4) start logging same-timestamp prices at slip build; (5) whether TD-based structures are allowed on slips.

## 7. Files and reproduction
```
research/sgp_correlation/REPORT.md
research/sgp_correlation/empirical_corr.py      -> data/empirical_pairs.json   (python3 research/sgp_correlation/empirical_corr.py, ~40 s)
research/sgp_correlation/slip_history.py        -> data/slip_history.json      (+ data/inputs/ frozen copies, MANIFEST.json)
research/sgp_correlation/validate_copula.py     -> data/copula_validation.json
research/sgp_correlation/correlation.py, generator_rules.json, tests/test_correlation.py   (python3 -m pytest research/sgp_correlation/tests)
research/sgp_correlation/data/public_sources.json   (public claims, URLs, pull time)
research/sgp_correlation/make_tables.py         (renders the tables in this report from the JSON)
```
