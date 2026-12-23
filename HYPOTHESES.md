# Hypotheses

One line each: idea | how tested | result. Only proven ideas move into a model.

- 12-zone overlap (player target zones x QB spray x defense zone weakness) predicts WR/TE/RB breakouts beyond usage | `engines/matchup12/audit.py`, walk-forward 2025 wk9-18 + 2026 wk9-14, top-10 hits vs usage-only | NOT PROVEN: +2 / 0 hits, CIs include 0 (2026-12-16)
- def_fit (defense weak where his targets land) adds to usage | same | +3 (2026), +2 (2025), CIs touch 0: lean, kept in champion (2026-12-16)
- Opponent positional PPR allowed improves q90 PPR | same | q90 loss better in both seasons (2025 CI excludes 0), hits mixed (2026-12-16)
- Blitz rate x quick-release QB x short-target share | same | no effect (2026-12-16)
- Light box x RB carry share x RYOE | same | +2 / +1 hits, CIs include 0 (2026-12-16)
- Wind 15+ mph cuts 20+ yd production | 2021-25 outdoor targets, YPA x share | x0.74 at 20+, x0.955 at 10-19 (n 5,260 windy targets): applied in grid weather factor (2026-12-16)
- Freezing precip cuts deep production | same | no deep effect (x1.01, n 646); short/intermediate x0.88 (2026-12-16)
- Teammate out at his position (vacated target/carry share) lifts breakouts beyond usage | `engines/matchup12/role_study.py`, lift vs walk-forward usage model | 1.71 (CI 1.05-2.47) 2025, 1.51 (0.87-2.22) 2026; RB 2.22 / 1.52: HOLDS, in champion (2026-12-16)
- Opposing defensive starters out (DL / LB / secondary) lift breakouts | same | secondary 1.07 / 1.02, LB 0.96 / 2.09 (n 22-24), DL n<10: NOT PROVEN (2026-12-16)
- Own QB change opens opportunities | same | 0.82 / 0.91: no (2026-12-16)
- Weak or blitz-weak opposing QB (short drives) lifts breakouts | same | 0.95-1.27, blitz collapse 1.13 / 0.89, 3-and-out 1.22 / 1.02: NOT PROVEN (2026-12-16)
- 2026-12-16 market_edge (team total, win prob, pre-KO FanDuel yds line vs L7) adds top-10 breakout hits | edge_layer ablation wk9-end | KEEP vs usage (2025 +13 CI +6..+21, 2026 +7); on top of champion 2025 +11 / 2026 0 = insufficient
- 2026-12-16 drive_starve_lift (opp 3-and-out, 3rd-down conv, plays/drive) | same | REJECT (+1/0, RMSE worse both)
- 2026-12-16 def_injury_boost (opp DB / front-7 regulars Out/Doubtful on report) | same | REJECT (+1/+1, RMSE worse both; +3 on champion 2026 only)
- 2026-12-16 alignment_match (throw lane / run direction vs allowance) | same | INSUFFICIENT (2025 -1, 2026 +3)
