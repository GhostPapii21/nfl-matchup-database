"""Tag the Week 14 rule-1 legs with opponent vs position, season target share and last-3 form (2026 weeks 1-13).
Uses the 2024-25 result (injury_counterweights.py): soft opponent (top third in yards/catches allowed to the position)
erased the under edge; high target share and a hot last 3 (above the line) strengthened it.
"""
from pathlib import Path
import numpy as np, pandas as pd
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]; NV = ROOT / "data/historical/nflverse"
def norm(s): return " ".join(str(s).lower().replace(".", "").replace("'", "").replace(" jr", "").replace(" sr", "").replace(" iii", "").replace(" ii", "").split())
p = pd.read_parquet(NV / "pbp_2026_w1_13_pulled_20261208T1827ET.parquet",
                    columns=["game_id", "week", "season_type", "posteam", "defteam", "receiver_player_id", "play_type", "two_point_attempt", "complete_pass", "receiving_yards"])
p = p[(p.season_type == "REG") & (p.play_type == "pass") & (p.two_point_attempt == 0) & p.receiver_player_id.notna()]
ros = pd.read_parquet(NV / "roster_weekly_2026_pulled_20261211T2112Z.parquet").sort_values("week").drop_duplicates("gsis_id", keep="last")
ros["nm"] = ros.full_name.map(norm)
p = p.merge(ros[["gsis_id", "position"]], left_on="receiver_player_id", right_on="gsis_id", how="left")
pg = p.groupby(["game_id", "week", "posteam", "defteam", "receiver_player_id", "position"]).agg(t=("complete_pass", "size"), rec=("complete_pass", "sum"),
                                                                                                yds=("receiving_yards", lambda x: x.fillna(0).sum())).reset_index()
tt = pg.groupby(["game_id", "posteam"]).t.sum().rename("tt"); pg = pg.join(tt, on=["game_id", "posteam"])
allow = pg.groupby(["game_id", "defteam", "position"])[["yds", "rec"]].sum().reset_index().groupby(["defteam", "position"])[["yds", "rec"]].mean()
allow["yds_pct"] = allow.groupby("position").yds.rank(pct=True); allow["rec_pct"] = allow.groupby("position").rec.rank(pct=True)
pl = pg.sort_values("week").groupby("receiver_player_id").agg(share=("t", "sum"), tt=("tt", "sum"), l3_yds=("yds", lambda x: x.tail(3).mean()),
                                                                l3_rec=("rec", lambda x: x.tail(3).mean()))
pl["share"] = pl.share / pl.tt
legs = pd.read_csv(HERE / "wk14_injury_legs.csv"); legs = legs[legs.rule.str.startswith("1")].copy()
legs["nm"] = legs.player.map(norm)
legs = legs.merge(ros[["nm", "gsis_id", "team"]], on=["nm", "team"], how="left")
legs = legs.join(pl, on="gsis_id")
gm = legs.game_id.str.split("_")
legs["opp"] = [g[3] if t == g[2] else g[2] for g, t in zip(gm, legs.team)]
legs["opp_pct"] = [allow.loc[(o, pos), "rec_pct" if mk == "receptions" else "yds_pct"] if (o, pos) in allow.index else np.nan
                   for o, pos, mk in zip(legs.opp, legs.pos, legs.market)]
legs["form_gap"] = np.where(legs.market == "receptions", legs.l3_rec - legs.best_line, (legs.l3_yds - legs.best_line) / 10)
def verdict(r):
    if r.opp_pct >= 2 / 3: return "SKIP: soft matchup (edge gone in 2024-25)"
    plus = []
    if r.share >= 0.20: plus.append("high target share")
    if r.form_gap > 0.83: plus.append("hot last 3")
    if r.opp_pct < 1 / 3: plus.append("tough matchup")
    return "KEEP" + (" + " + ", ".join(plus) if plus else "")
legs["verdict"] = legs.apply(verdict, axis=1)
legs.to_csv(HERE / "wk14_injury_legs_tagged.csv", index=False)
pd.set_option("display.width", 250)
print(legs[["player", "team", "pos", "opp", "market", "best_book", "best_line", "best_price", "share", "l3_yds", "l3_rec", "opp_pct", "verdict", "inj_type"]]
      .sort_values(["verdict", "player"]).round(2).to_string())
