"""sim_v7 walk-forward on 2024 weeks 10-18: the reserved independent historical block for Equations V/W/X.

Same call as research/mnf_grade_2026-12-01/simv7_bt26_fresh.py (frozen-lock exclusion off so every game is scored).
Engine code and defaults unchanged. Output stays under runs/ (not committed: rebuildable).
"""
from engines.sim_v7 import data as D, calibration as C
D.lock_game_ids = lambda: set()
C.backtest(2024, range(10, 19), n=4000).to_parquet("runs/eq_vwx/bt24.parquet")
