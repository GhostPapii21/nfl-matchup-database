# Game-script volume term (2026-11-30)

Asked for after MNF CAR@TB review: Tampa Bay runs almost every play once it leads (wk7 vs CAR: 11 dropbacks, 47 runs).

Tested in the spatial volume model (`engines/spatial/fit.py`), walk-forward, each week fitted on earlier games only,
predicting team targetable passes and designed rushes given the actual final margin. Dev = 2025 wk5-18, eval = 2026 wk4-12.

1. **Team-specific script slope** (ridge-shrunk, k = 1.5k-24k): no gain on either block (`results.json`, CIs include 0).
   Kept in code, **off by default** (`SCRIPT_K = {}`). TB has the most negative slope in the league.
2. **Bent league curve** (`SCRIPT_FORM = "hinge"`): extra slope past a one-score margin. Beats the straight line on
   both blocks (`hinge_vs_linear.json`): pass log score -0.020 (dev, 90% CI -0.038..-0.003) and -0.023 (eval,
   -0.043..-0.001); pass MAE 5.66 -> 5.58 (dev), 6.45 -> 6.22 (eval); rush MAE 5.32 -> 5.27, 4.64 -> 4.54. Leading-8+
   pass over-projection cut from +1.7 to +0.6 (dev) and +1.5 to +0.5 (eval). **On by default.**
3. Player walk-forward (266 games, `player_walkforward_hinge_vs_linear.json`): unconditional player CRPS unchanged
   (all CIs include 0). Expected: the margin is unknown pregame, so the gain is in script-conditional outputs.

    PYTHONPATH=. python3 research/script_slope_2026-11-30/backtest.py --out research/script_slope_2026-11-30/results.json
    SCRIPT_FORM_TEST=hinge PYTHONPATH=. python3 research/script_slope_2026-11-30/backtest.py --out research/script_slope_2026-11-30/results_hinge.json
