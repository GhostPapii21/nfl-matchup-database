"""Market-board situation flags on FanDuel rushing main rungs (2026 wk8-12): does the history-minus-line gap, or an
automatic role-change flag (teammate absent -> active-set share jumps), separate overs from unders? Descriptive, small n."""
import numpy as np, pandas as pd, json
from common import OUT, boot, dump
import compare as C  # rebuilds lr (ladder rows joined to RB-G eval rows)

W = pd.read_parquet(OUT / "workload_rows.parquet")
lr = C.lr.copy()
m0 = lr[np.abs(lr.off) <= 2.6].copy()
m0 = m0.loc[m0.groupby(["game_id", "player_id"]).off.apply(lambda s: s.abs().idxmin())]
m0 = m0.merge(W[["game_id", "player_id", "ry_L13", "ry_L5", "share_ew", "share_norm", "car_L13", "team_rb_exp"]], on=["game_id", "player_id"])
m0["o"] = (m0.rush_yds > m0.rung).astype(float)
m0["promo"] = m0.share_norm / m0.share_ew.clip(lower=0.02) >= 1.3
m0["hist_gap"] = (m0.ry_L13 - m0.main_line) / m0.main_line.clip(lower=10)
m0["proj_gap"] = (np.array([q[50] for q in m0.q_rush]) - m0.main_line) / m0.main_line.clip(lower=10)
out = {"n": len(m0), "games": int(m0.game_id.nunique()), "overall_hit": round(m0.o.mean(), 3), "fd_implied": round(m0.be.mean(), 3)}
def grp(mask, nm):
    s = m0[mask]; out[nm] = {"n": int(len(s)), "hit": round(s.o.mean(), 3) if len(s) else None, "fd_implied": round(s.be.mean(), 3) if len(s) else None}
grp(m0.promo, "role_promotion_flag"); grp(~m0.promo, "no_role_change")
grp(m0.hist_gap >= 0.15, "W13_avg_15pct_above_line"); grp(m0.hist_gap <= -0.15, "W13_avg_15pct_below_line"); grp(m0.hist_gap.abs() < 0.15, "W13_avg_near_line")
grp(m0.proj_gap >= 0.15, "RBG_median_15pct_above_line"); grp(m0.proj_gap <= -0.15, "RBG_median_15pct_below_line")
grp((m0.hist_gap >= 0.15) & m0.promo, "avg_above_and_promo")
grp((m0.hist_gap <= -0.15) & m0.promo, "avg_below_and_promo (backup became starter)")
dump("market_flags.json", out); print(json.dumps(out, indent=1))
