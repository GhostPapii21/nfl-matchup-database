"""Grade the Week 14 rule-1 legs (unders) against final nflverse weekly stats. argv[1] = stats_player_week_2026.parquet,
argv[2] = snap_counts_2026.parquet (to tell 0-catch games from inactive = void)."""
import sys
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent
def norm(s): return " ".join(str(s).lower().replace(".", "").replace("'", "").replace(" jr", "").replace(" sr", "").replace(" iii", "").replace(" ii", "").split())
pay = lambda a: np.where(a > 0, a / 100, 100 / -np.minimum(a, -100))
st = pd.read_parquet(sys.argv[1]); st = st[st.week == 14]; st["nm"] = st.player_display_name.map(norm)
sn = pd.read_parquet(sys.argv[2]); sn = sn[(sn.week == 14) & (sn.offense_snaps > 0)]; sn["nm"] = sn.player.map(norm)
L = pd.read_csv(HERE / "wk14_injury_legs_tagged.csv")
L = L.merge(st[["nm", "team", "receiving_yards", "receptions"]], on=["nm", "team"], how="left")
played = set(zip(sn.nm, sn.team))
L["played"] = [(a, b) in played or not np.isnan(y) for a, b, y in zip(L.nm, L.team, L.receiving_yards)]
L[["receiving_yards", "receptions"]] = L[["receiving_yards", "receptions"]].fillna(0)
L["actual"] = np.where(L.market == "receptions", L.receptions, L.receiving_yards)
L = L[L.played].copy()
L["fd_line"] = L.fanduel.str.split().str[0].astype(float, errors="ignore")
L["fd_price"] = L.fanduel.str.split().str[1]
L["win"] = L.actual < L.best_line; L["profit"] = np.where(L.win, pay(L.best_price.astype(float)), -1.0)
fd = L[L.fanduel != "no line"].copy(); fd["fl"] = fd.fanduel.str.split().str[0].astype(float); fd["fp"] = fd.fanduel.str.split().str[1].astype(float)
fd["win"] = fd.actual < fd.fl; fd["profit"] = np.where(fd.win, pay(fd.fp), -1.0)
def s(x, lab): print(f"{lab}: {int(x.win.sum())}/{len(x)} = {x.win.mean():.1%}, ROI {x.profit.mean():+.1%}")
s(L, "All legs, best book"); s(fd, "All legs, FanDuel price")
s(L[L.inj_type.isin(["hamstring", "ankle"])], "Hamstring/ankle")
s(L[L.verdict.str.startswith("KEEP")], "KEEP"); s(L[L.verdict.str.startswith("SKIP")], "SKIP (soft matchup)")
s(L[L.verdict.str.count(",") >= 1], "KEEP with 2+ flags")
for m, x in L.groupby("market"): s(x, m)
L.to_csv(HERE / "wk14_graded.csv", index=False)
print(L[["player", "market", "best_line", "actual", "win", "verdict"]].sort_values("player").to_string())
