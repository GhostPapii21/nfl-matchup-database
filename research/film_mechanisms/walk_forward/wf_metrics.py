"""Walk-forward metrics for film/data mechanism lessons (refs NFL-98/99/100). Shadow only.
compute(pbp, ftn, roster, games, weeks) -> dict of team-, player- and league-level metrics on the given weeks.
Same definitions are used for the wk1-12 baseline (frozen in the prereg) and for wk14+ grading."""
import numpy as np, pandas as pd

def prep(pbp, ftn, roster, weeks):
    p = pbp[(pbp.week.isin(weeks)) & (pbp.season_type == "REG")].copy()
    f = ftn.rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"})
    keep = [c for c in ["game_id", "play_id", "n_defense_box", "n_blitzers", "is_play_action"] if c in f.columns]
    p = p.merge(f[keep], on=["game_id", "play_id"], how="left")
    sc = p[((p["pass"] == 1) | (p.rush == 1)) & (p.two_point_attempt != 1)].copy()
    sc["pressure"] = ((sc.qb_hit == 1) | (sc.sack == 1)).astype(float)
    sc["blitz"] = (sc.n_blitzers > 0).astype(float).where(sc.n_blitzers.notna())
    sc["heavy7"] = (sc.n_defense_box >= 7).astype(float).where(sc.n_defense_box.notna())
    ros = roster.sort_values("week").drop_duplicates("gsis_id", keep="last")
    pos = dict(zip(ros.gsis_id, ros.position))
    sc["rec_pos"] = sc.receiver_player_id.map(pos); sc["rush_pos"] = sc.rusher_player_id.map(pos)
    return sc

def compute(pbp, ftn, roster, games, weeks):
    sc = prep(pbp, ftn, roster, weeks)
    P = sc[sc["pass"] == 1]; R = sc[sc.rush == 1]; db = sc[sc.qb_dropback == 1]
    g = games[(games.season == 2026) & (games.game_type == "REG") & (games.week.isin(weeks)) & games.result.notna()]
    pdiff = pd.concat([g[["home_team", "result"]].rename(columns={"home_team": "team"}), g[["away_team", "result"]].assign(result=lambda d: -d.result).rename(columns={"away_team": "team"})])
    ngames = pdiff.groupby("team").size()
    T = pd.DataFrame({"off_epa_play": sc.groupby("posteam").epa.mean(), "def_epa_play": sc.groupby("defteam").epa.mean(),
        "def_pass_epa": P.groupby("defteam").epa.mean(), "def_rush_epa": R.groupby("defteam").epa.mean(), "off_pass_epa": P.groupby("posteam").epa.mean(),
        "off_success": sc.groupby("posteam").success.mean(), "def_success": sc.groupby("defteam").success.mean(),
        "def_third_down_conv": sc[sc.down == 3].groupby("defteam").third_down_converted.mean(), "off_third_down_conv": sc[sc.down == 3].groupby("posteam").third_down_converted.mean(),
        "def_third_avg_togo": sc[sc.down == 3].groupby("defteam").ydstogo.mean(),
        "def_pressure_rate": P.groupby("defteam").pressure.mean(), "off_pressure_rate": P.groupby("posteam").pressure.mean(),
        "def_epa_blitz": db[db.blitz == 1].groupby("defteam").epa.mean(), "def_epa_noblitz": db[db.blitz == 0].groupby("defteam").epa.mean(),
        "te_yds_allowed_pg": P[P.rec_pos == "TE"].groupby("defteam").receiving_yards.sum() / ngames,
        "point_diff_pg": pdiff.groupby("team").result.mean(), "games": ngames,
        "rb_ypc_allowed": R[R.rush_pos == "RB"].groupby("defteam").yards_gained.mean()})
    wr = P[(P.rec_pos == "WR") & P.receiver_player_id.notna()]
    wg = wr.groupby(["game_id", "week", "posteam", "defteam", "receiver_player_id"]).agg(targets=("play_id", "size"), yds=("receiving_yards", "sum"), c20=("receiving_yards", lambda s: (s >= 20).sum()), long=("receiving_yards", "max")).reset_index()
    wg["yds"] = wg.yds.fillna(0)
    T["wr100_allowed_pg"] = wg[wg.yds >= 100].groupby("defteam").size().reindex(T.index).fillna(0) / ngames
    T["wr100_for_pg"] = wg[wg.yds >= 100].groupby("posteam").size().reindex(T.index).fillna(0) / ngames
    rec = P[P.receiver_player_id.notna()].groupby(["posteam", "receiver_player_name"]).size().rename("tg").reset_index()
    top = rec.sort_values("tg", ascending=False).drop_duplicates("posteam").set_index("posteam").receiver_player_name
    rbp = R[R.rush_pos == "RB"].groupby(["posteam", "rusher_player_name"]).agg(car=("play_id", "size"), ypc=("yards_gained", "mean")).reset_index()
    qbp = db.groupby(["posteam", "passer_player_name"]).agg(db=("play_id", "size"), epa=("epa", "mean")).reset_index()
    hi = wg[wg.targets >= 8]
    lg = {"epa_clean": float(db[db.pressure == 0].epa.mean()), "epa_pressured": float(db[db.pressure == 1].epa.mean()),
          "epa_blitz": float(db[db.blitz == 1].epa.mean()), "epa_noblitz": float(db[db.blitz == 0].epa.mean()),
          "rb_ypc_light": float(R[(R.rush_pos == "RB") & (R.heavy7 == 0)].yards_gained.mean()), "rb_ypc_heavy7": float(R[(R.rush_pos == "RB") & (R.heavy7 == 1)].yards_gained.mean()),
          "wr100_c20_8tgt": float(hi[hi.yds >= 100].c20.mean()) if (hi.yds >= 100).any() else None, "wrnot100_c20_8tgt": float(hi[hi.yds < 100].c20.mean()) if (hi.yds < 100).any() else None,
          "wr100_share_long40": float((wg[wg.yds >= 100].long >= 40).mean()) if (wg.yds >= 100).any() else None,
          "n_dropbacks": int(len(db)), "n_wr100": int((wg.yds >= 100).sum()), "n_wr_8tgt": int(len(hi)), "n_rb_carries": int((R.rush_pos == "RB").sum())}
    v = T.dropna(subset=["point_diff_pg", "off_epa_play"])
    lg["r_offepa_pointdiff"] = float(v.off_epa_play.corr(v.point_diff_pg)) if len(v) > 5 else None
    v = T.dropna(subset=["def_third_down_conv", "def_third_avg_togo"])
    lg["r_def3rd_togo"] = float(v.def_third_down_conv.corr(v.def_third_avg_togo)) if len(v) > 5 else None
    return {"teams": T, "top_target": top, "rb": rbp, "qb": qbp, "league": lg, "wr_games": wg}
