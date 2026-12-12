"""Frozen parameters for the receiver/TE breakdown.

Every number below is copied unchanged from the Week 6-12 walk-forward backtests on the box
(/workspace/nfl-sim/backtest/props_wk6_12_2026/run_tiered_backtest.py and run_defense_range_backtest.py,
Dec 5 2026). They were fixed before grading and are NOT tuned here. Changing any of them needs Rico's OK.
"""
SEASON_DEFAULT = 2026

# ---- tiers (run_tiered_backtest.py) ----
WINDOW = 6                       # tier features: last <=6 prior games the player appeared in
MIN_PRIOR = 2                    # fewer prior games -> no projection
REFS = {"WR": (0.20, 60.0, 0.85), "TE": (0.15, 40.0, 0.70)}   # (target share, rec yds/g, offense snap share)
COMP_CAP = 1.5
TIER_A_MIN, TIER_B_MIN = 1.00, 0.60
PSEUDO_G = 4                     # pseudo-games shrinking defense yds/g toward league mean
N_WEAK, N_STRONG = 6, 6
COEF_UP = {"A": 0.20, "B": 0.10, "C": 0.05}
COEF_DN = {"A": 0.10, "B": 0.05, "C": 0.00}
FCAP = (0.85, 1.20)
WIDEN = 1.5
GAP_YDS = 10.0                   # call threshold vs the FanDuel yards line

# ---- plain median + range (run_defense_range_backtest.py) ----
Q_LO, Q_HI = 20, 80              # nominal 60% range
MIN_FULL = 5
DISP_CONST = 10.0

# ---- descriptive split thresholds (labels only; never feed the projection) ----
SPLIT_TOP_N = 10                 # "heavy" = top-10 of 32 defenses; "light" = bottom-10
STRENGTH_DELTA = 0.15            # +-15% vs the player's own prior average to be called a strength / weakness
SPLIT_MIN_N = 2
N_DEFENDERS = 4                  # primary coverage defenders listed per opponent
QB_RANK_MIN_DB = 100             # QBs with >= this many prior dropbacks enter the pressure-drop rank

BACKTEST_CAVEAT = (
    "RESEARCH ONLY - NOT A PICK. Weeks 6-12 walk-forward (817 FanDuel lines): FanDuel's line beat these "
    "projections (MAE 21.62 vs ~23.4); the 60% ranges held only ~46% of actuals (1.5x widened ~62%); "
    "higher-alt line+10 calls hit ~38-39% vs a 35.1% base rate, CI includes the base rate. Not proven. "
    "The call column must not feed slips or projection numbers."
)
