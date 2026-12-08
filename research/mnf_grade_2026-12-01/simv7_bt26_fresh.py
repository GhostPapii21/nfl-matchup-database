"""sim_v7 walk-forward for 2026 wk4-12 on the w1_12 pbp file and a fresh nflverse games.csv (market spreads for every
week; the committed games.csv stops at week 6), with frozen-lock exclusion off so every game is scored."""
import sys
from engines.sim_v7 import data as D, calibration as C
D.PBP_FILES[2026] = "data/historical/nflverse/pbp_2026_w1_12_pulled_20261130T0230Z.parquet"
D.GAMES_FILE = "runs/simv7_wf/games_fresh_20261201.csv"
D.lock_game_ids = lambda: set()
C.backtest(2026, range(4, 13), n=4000).to_parquet("runs/simv7_wf/bt26_fresh.parquet")
