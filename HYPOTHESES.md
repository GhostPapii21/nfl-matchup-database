# Hypotheses

One line each: idea | how tested | result. Only proven ideas move into a model.

- 12-zone overlap (player target zones x QB spray x defense zone weakness) predicts WR/TE/RB breakouts beyond usage | `engines/matchup12/audit.py`, walk-forward 2025 wk9-18 + 2026 wk9-14, top-10 hits vs usage-only | NOT PROVEN: +2 / 0 hits, CIs include 0 (2026-12-16)
- def_fit (defense weak where his targets land) adds to usage | same | +3 (2026), +2 (2025), CIs touch 0: lean, kept in champion (2026-12-16)
- Opponent positional PPR allowed improves q90 PPR | same | q90 loss better in both seasons (2025 CI excludes 0), hits mixed (2026-12-16)
- Blitz rate x quick-release QB x short-target share | same | no effect (2026-12-16)
- Light box x RB carry share x RYOE | same | +2 / +1 hits, CIs include 0 (2026-12-16)
- Wind 15+ mph cuts 20+ yd production | 2021-25 outdoor targets, YPA x share | x0.74 at 20+, x0.955 at 10-19 (n 5,260 windy targets): applied in grid weather factor (2026-12-16)
- Freezing precip cuts deep production | same | no deep effect (x1.01, n 646); short/intermediate x0.88 (2026-12-16)
