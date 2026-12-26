"""Do opponent weakness vs the position, target share, or recent form counter the rule-1 unders?
2024-25 practice-report-only props (injury_rows.csv). Opponent: receiving yards allowed per game to the prop player's
position, season to date before that week (ranked within season-week: 1 = most allowed). Recent form: last-3 receiving
yards (or receptions) vs the line. Target share: season-to-date share before the week. Prints under hit/ROI by tercile.
"""
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]; NV = ROOT / "data/historical/nflverse"
rng = np.random.default_rng(9)
d = pd.read_csv(HERE / "injury_rows.csv")
d = d[d.actual.notna() & d.base_targets.notna() & (d.base_targets >= 2)]
st = pd.concat([pd.read_parquet(NV / f"stats_player_week_{y}.parquet") for y in (2024, 2025)])
st = st[(st.season_type == "REG") & st.position.isin(["WR", "TE", "RB"])]
# defense allowed by position per game, season to date before week w
a = st.groupby(["season", "week", "opponent_team", "position"]).agg(yds=("receiving_yards", "sum"), rec=("receptions", "sum")).reset_index()
a = a.sort_values(["season", "opponent_team", "position", "week"])
g = a.groupby(["season", "opponent_team", "position"])
a["allow_yds"] = g.yds.transform(lambda x: x.shift().expanding().mean()); a["allow_rec"] = g.rec.transform(lambda x: x.shift().expanding().mean())
# need the allowed figure entering week w even if the defense had a bye: carry forward
def opp_allow(r):
    x = a[(a.season == r.season) & (a.opponent_team == r.opp) & (a.position == r.position) & (a.week <= r.week)]
    return x.iloc[-1][["allow_yds", "allow_rec"]] if len(x) else pd.Series({"allow_yds": np.nan, "allow_rec": np.nan})
d["opp"] = np.where(d.team == d.home, d.away, d.home)
d[["allow_yds", "allow_rec"]] = d.apply(opp_allow, axis=1)
d["allow"] = np.where(d.market == "receptions", d.allow_rec, d.allow_yds)
d["allow_pct"] = d.groupby(["season", "week", "position", "market"]).allow.rank(pct=True)   # 1 = most allowed
st = st.sort_values(["player_id", "season", "week"]); gg = st.groupby(["player_id", "season"])
st["l3_yds"] = gg.receiving_yards.transform(lambda x: x.shift().rolling(3, min_periods=2).mean())
st["l3_rec"] = gg.receptions.transform(lambda x: x.shift().rolling(3, min_periods=2).mean())
d = d.merge(st[["season", "week", "player_id", "l3_yds", "l3_rec"]], on=["season", "week", "player_id"], how="left")
d["form_gap"] = np.where(d.market == "receptions", d.l3_rec - d.line, (d.l3_yds - d.line) / 10)
pay = lambda a_: np.where(a_ > 0, a_ / 100, 100 / -np.minimum(a_, -100))
d["uh"] = (d.actual < d.line).astype(float); d["ru"] = np.where(d.actual < d.line, pay(d.under), -1.0)
po = d[d.game_status.isna() & d.prac.notna()].copy()
def ci(x, gid):
    s = pd.DataFrame({"x": x, "g": gid}).groupby("g").x.agg(["sum", "count"]).values
    ix = rng.integers(0, len(s), (2000, len(s))); v = s[ix, 0].sum(1) / s[ix, 1].sum(1)
    return f"[{np.percentile(v, 5):+.3f}, {np.percentile(v, 95):+.3f}]"
for col, lab in (("allow_pct", "opponent allows to position (pct rank, high = soft)"), ("base_tshare", "season target share"),
                 ("form_gap", "last-3 vs line (yds/10 or catches)")):
    z = po.dropna(subset=[col]).copy(); z["bin"] = pd.qcut(z[col], 3, labels=["low", "mid", "high"])
    print(f"\n{lab}  (n={len(z)})")
    for b, x in z.groupby("bin", observed=True):
        yrs = " ".join(f"{s}:{x[x.season == s].ru.mean():+.3f}" for s in (2024, 2025))
        print(f"  {b:4s} n={len(x):4d} range {x[col].min():.2f}-{x[col].max():.2f}  under hit {x.uh.mean():.3f}  ROI {x.ru.mean():+.3f} {ci(x.ru.values, x.game_id.values)}  by season {yrs}")
po.to_csv(HERE / "injury_counterweights_rows.csv", index=False)
