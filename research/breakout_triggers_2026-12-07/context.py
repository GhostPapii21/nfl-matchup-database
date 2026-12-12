"""Why targets swing, QBs vs the blitz on 3rd/4th down, backup QBs, and how lines moved. 2024-2026.

python research/breakout_triggers_2026-12-07/context.py --data /tmp/bt --out /tmp/bt/out

1. Targets: split each WR/TE's game-to-game target swing into team pass volume (dropbacks) vs his share of targets,
   and test how much of the team's dropbacks is knowable pre-game (spread, total, recent volume) vs game script.
2. Blitz: FTN charting (n_blitzers >= 1) joined to pbp. Per QB-season on 3rd/4th down dropbacks: success (first down or
   TD), sack rate, EPA, blitz vs no blitz. Is "handles the blitz" a stable QB trait (2024 vs 2025, split halves)?
   After 3rd-down blitz pressure, do teams run more on the next series?
3. Backup QBs: team points vs the implied team total when the starter changed, by season. Did the market over- or
   under-adjust? Same for the receivers' yards vs their lines.
4. Line moves: FanDuel prop lines 2026 (open = first saved snapshot, close = last before kickoff). When the line moved,
   did the result follow the move? Against which line?
"""
from __future__ import annotations

import argparse
import json

import numpy as np
import pandas as pd

NV = "data/historical/nflverse"
RNG = np.random.default_rng(11)


def ci(v, n=2000):
    v = np.asarray(v, dtype=float)
    v = v[~np.isnan(v)]
    if len(v) < 5:
        return [np.nan, np.nan]
    return np.percentile([RNG.choice(v, len(v)).mean() for _ in range(n)], [2.5, 97.5]).tolist()


def targets(out: str) -> dict:
    pg = pd.read_parquet(f"{out}/player_games.parquet")
    tg = pd.read_parquet(f"{out}/team_games.parquet")
    pg = pg[pg.grp.isin(["WR", "TE"]) & (pg.n_prior >= 4) & (pg.tshare_l8 >= .12)].copy()
    # decomposition: targets = team_targets x share. log-variance split around the player's own trailing mean
    pg["exp_t"] = pg.tshare_l8 * pg.team_targets.groupby(pg.team).transform(lambda s: s.shift(1).rolling(8, 1).mean())
    pg = pg.dropna(subset=["exp_t"])
    pg = pg[pg.exp_t > 0]
    vol_ratio = pg.team_targets / pg.team_targets.groupby(pg.team).transform(lambda s: s.shift(1).rolling(8, 1).mean())
    share_ratio = pg.tshare / pg.tshare_l8
    lt = np.log((pg.targets + .5) / (pg.exp_t + .5))
    lv = np.log(vol_ratio.clip(.2, 5))
    ls = np.log(share_ratio.clip(.05, 20))
    ok = lt.notna() & lv.notna() & ls.notna() & np.isfinite(ls)
    res = {"n_player_games": int(ok.sum()),
           "sd_log_targets_vs_expected": float(lt[ok].std()),
           "sd_log_team_volume": float(lv[ok].std()), "sd_log_share": float(ls[ok].std()),
           "share_of_variance_from_team_volume": float(lv[ok].var() / (lv[ok].var() + ls[ok].var())),
           "share_of_variance_from_target_share": float(ls[ok].var() / (lv[ok].var() + ls[ok].var()))}
    # share stability: correlation of share in odd vs even games within a season (a skill check)
    pg["k"] = pg.groupby(["pid", "season"]).cumcount()
    s = pg.groupby(["pid", "season", pg.k % 2]).tshare.mean().unstack()
    s = s.dropna()
    res["target_share_split_half_r"] = float(s[0].corr(s[1]))
    # team dropbacks: what is knowable pregame
    env = pd.read_parquet(f"{out}/player_games.parquet")[["game_id", "team", "team_spread", "implied_tt"]]
    t = tg.merge(env.drop_duplicates(["game_id", "team"]), on=["game_id", "team"], how="left")
    gm = pd.read_csv(f"{NV}/games.csv")[["game_id", "total_line"]]
    t = t.merge(gm, on="game_id", how="left").dropna(subset=["dropbacks_l4", "team_spread"])
    t = t[t.dropbacks_l4 > 0]
    from sklearn.linear_model import LinearRegression
    X = t[["dropbacks_l4", "team_spread", "total_line"]]
    y = t.dropbacks
    tr = t.season == 2024
    m = LinearRegression().fit(X[tr], y[tr])
    te = ~tr
    pred = m.predict(X[te])
    res["dropbacks_pregame_r2_heldout"] = float(1 - ((y[te] - pred) ** 2).sum() / ((y[te] - y[te].mean()) ** 2).sum())
    res["dropbacks_pregame_coefs"] = dict(zip(X.columns, np.round(m.coef_, 3).tolist()))
    res["dropbacks_sd_game"] = float(y.std())
    res["dropbacks_resid_sd_heldout"] = float((y[te] - pred).std())
    # how much of the miss is game script: realized margin
    t["margin"] = t.merge(pd.read_parquet(f"{out}/player_games.parquet")[["game_id", "team", "pts", "opp_pts"]].drop_duplicates(
        ["game_id", "team"]), on=["game_id", "team"], how="left").eval("pts - opp_pts").values
    t2 = t[te].copy()
    t2["resid"] = y[te] - pred
    res["dropbacks_resid_vs_margin_r"] = float(t2.resid.corr(t2.margin))
    res["dropbacks_per_7pts_trailing"] = float(-np.polyfit(t2.margin.fillna(0), t2.resid, 1)[0] * 7)
    return res


def blitz(data: str, out: str) -> dict:
    cols = ["game_id", "play_id", "season", "week", "posteam", "down", "ydstogo", "qb_dropback", "pass_attempt", "rush_attempt",
            "sack", "qb_hit", "first_down", "touchdown", "epa", "passer_player_name", "passer_player_id", "drive", "interception",
            "yards_gained"]
    pb = [pd.read_parquet(f"{NV}/play_by_play_2024.parquet", columns=cols), pd.read_parquet(f"{data}/pbp_2025.parquet", columns=cols),
          pd.read_parquet(f"{NV}/pbp_2026_w1_12_pulled_20261201T1507Z.parquet", columns=cols)]
    p = pd.concat(pb, ignore_index=True)
    ftn = pd.concat([pd.read_parquet(f"{NV}/charting/ftn_charting_{y}.parquet",
                                     columns=["nflverse_game_id", "nflverse_play_id", "n_blitzers", "n_pass_rushers", "is_qb_out_of_pocket"])
                     for y in (2024, 2025, 2026)])
    ftn = ftn.rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"})
    ftn["play_id"] = ftn.play_id.astype(float)
    p["play_id"] = p.play_id.astype(float)
    p = p.merge(ftn, on=["game_id", "play_id"], how="left")
    db = p[(p.qb_dropback == 1) & p.down.isin([3, 4]) & p.n_blitzers.notna()].copy()
    db["blitz"] = (db.n_blitzers >= 1).astype(int)
    db["success"] = ((db.first_down == 1) | (db.touchdown == 1)).astype(int)
    db["qb"] = db.passer_player_name
    res = {"n_3rd4th_dropbacks": int(len(db)), "blitz_rate": float(db.blitz.mean())}
    lg = db.groupby("blitz").agg(n=("success", "size"), success=("success", "mean"), sack=("sack", "mean"), epa=("epa", "mean"))
    res["league_3rd4th_by_blitz"] = lg.round(3).reset_index().to_dict("records")
    q = db.groupby(["qb", "season", "blitz"]).agg(n=("success", "size"), success=("success", "mean"), epa=("epa", "mean"),
                                                   sack=("sack", "mean")).unstack()
    q = q[(q[("n", 1)] >= 25) & (q[("n", 0)] >= 40)]
    q["blitz_edge"] = q[("success", 1)] - q[("success", 0)]
    q["blitz_epa_edge"] = q[("epa", 1)] - q[("epa", 0)]
    w = q["blitz_edge"].unstack("season")
    we = q["blitz_epa_edge"].unstack("season")
    res["qb_seasons"] = int(len(q))
    res["blitz_success_edge_r_2024_2025"] = float(w[2024].corr(w[2025])) if {2024, 2025} <= set(w.columns) else None
    res["blitz_success_edge_r_2025_2026"] = float(w[2025].corr(w[2026])) if {2025, 2026} <= set(w.columns) else None
    res["blitz_epa_edge_r_2024_2025"] = float(we[2024].corr(we[2025])) if {2024, 2025} <= set(we.columns) else None
    res["blitz_epa_edge_r_2025_2026"] = float(we[2025].corr(we[2026])) if {2025, 2026} <= set(we.columns) else None
    n_pairs = w.dropna(subset=[c for c in (2024, 2025) if c in w.columns]).shape[0]
    res["qb_pairs_2024_2025"] = int(n_pairs)
    # overall 3rd-down success (blitz or not) stability, for comparison
    o = db.groupby(["qb", "season"]).success.agg(["size", "mean"])
    o = o[o["size"] >= 60]["mean"].unstack()
    res["third_down_success_r_2024_2025"] = float(o[2024].corr(o[2025]))
    res["third_down_success_r_2025_2026"] = float(o[2025].corr(o[2026]))
    # 2026 table for the QBs in Rico's games
    t26 = q.xs(2026, level="season") if 2026 in q.index.get_level_values("season") else pd.DataFrame()
    if len(t26):
        tab = pd.DataFrame({"n_blitz": t26[("n", 1)], "succ_blitz": t26[("success", 1)], "succ_no_blitz": t26[("success", 0)],
                            "sack_blitz": t26[("sack", 1)], "epa_blitz": t26[("epa", 1)], "epa_no_blitz": t26[("epa", 0)]})
        tab.sort_values("succ_blitz").round(3).to_csv(f"{out}/qb_blitz_3rd4th_2026.csv")
    # after a failed 3rd/4th-down dropback vs a blitz (sack or no conversion), does the next series start with more runs?
    p = p.sort_values(["game_id", "play_id"])
    plays = p[(p.pass_attempt == 1) | (p.rush_attempt == 1)].copy()
    plays["series_first"] = plays.groupby(["game_id", "posteam", "drive"]).cumcount() < 3
    nxt = plays[plays.series_first][["game_id", "posteam", "drive", "rush_attempt"]].groupby(["game_id", "posteam", "drive"]).rush_attempt.mean()
    db["next_drive"] = db.drive + 1
    fail = db[db.success == 0]
    out_rows = []
    for (b), d in fail.groupby("blitz"):
        # first 3 plays of the team's next drive (drive numbers are shared across teams, so look up the team's next drive)
        keys = []
        for r in d[["game_id", "posteam", "drive"]].itertuples():
            nd = nxt.loc[(r.game_id, r.posteam)] if (r.game_id, r.posteam) in nxt.index.droplevel(2) else None
            if nd is None:
                continue
            later = nd[nd.index > r.drive]
            if len(later):
                keys.append(later.iloc[0])
        out_rows.append({"failed_3rd4th_vs_blitz": int(b), "n": len(keys), "next_drive_first3_run_rate": float(np.mean(keys))})
    res["next_drive_run_rate_after_failed_3rd4th"] = out_rows
    res["all_drives_first3_run_rate"] = float(nxt.mean())
    return res


def backup_qb(out: str) -> dict:
    pg = pd.read_parquet(f"{out}/player_games.parquet")
    t = pg.drop_duplicates(["game_id", "team"])[["game_id", "team", "season", "week", "qb_change", "qb_name", "implied_tt", "pts"]]
    t = t.dropna(subset=["implied_tt", "pts"])
    t["resid"] = t.pts - t.implied_tt
    res = {}
    for s, d in t.groupby("season"):
        for k, g in d.groupby("qb_change"):
            res[f"{s}_qb_change_{int(k)}"] = {"n": len(g), "pts_minus_implied": float(g.resid.mean()), "ci95": ci(g.resid)}
    allc = t[t.qb_change == 1]
    res["all_qb_change"] = {"n": len(allc), "pts_minus_implied": float(allc.resid.mean()), "ci95": ci(allc.resid)}
    # 2026 list of backup-QB team games, wk10-13
    l26 = t[(t.season == 2026) & (t.week >= 10) & (t.qb_change == 1)].sort_values("resid")
    res["list_2026_wk10_13"] = l26[["game_id", "team", "qb_name", "implied_tt", "pts", "resid"]].round(1).to_dict("records")
    # Miami 2026
    mia = t[(t.season == 2026) & (t.team == "MIA")].sort_values("week")
    res["miami_2026"] = mia[["week", "qb_name", "implied_tt", "pts", "resid"]].round(1).to_dict("records")
    return res


def line_moves(out: str) -> dict:
    r = pd.read_parquet(f"{out}/rows_prepped.parquet")
    r = r[(r.season == 2026) & r.open_line.notna()].copy()
    r["move"] = r.line - r.open_line
    res = {}
    for m, d in r.groupby("market"):
        thr = .5 if m == "player_receptions" else 2.5
        up, dn = d[d.move >= thr], d[d.move <= -thr]
        res[m] = {"n_rows": len(d), "share_moved": float((d.move.abs() >= thr).mean()),
                  "moved_up": {"n": len(up), "beat_open_over": float((up.actual > up.open_line).mean()) if len(up) else None,
                               "over_close": float((up.actual > up.line).mean()) if len(up) else None},
                  "moved_down": {"n": len(dn), "under_open": float((dn.actual < dn.open_line).mean()) if len(dn) else None,
                                 "under_close": float((dn.actual < dn.line).mean()) if len(dn) else None}}
    # which situations moved lines: mean move by trigger flag
    sits = {"qb_change": r.qb_change == 1, "teammate_out": r.vac >= .15, "team_total_26plus": r.implied_tt >= 26,
            "big_dog": r.team_spread >= 7, "big_fav": r.team_spread <= -7}
    res["mean_move_by_situation"] = {k: {m: round(float(r[v & (r.market == m)].move.mean()), 2) for m in r.market.unique()}
                                     for k, v in sits.items()}
    return res


def game_lines(data: str) -> dict:
    g = pd.read_csv(f"{data}/game_lines_open_close.csv")
    g = g[(g.book == "pinnacle") | (g.book == "fanduel")]
    gm = pd.read_csv(f"{NV}/games.csv")[["game_id", "home_score", "away_score", "home_team", "away_team"]]
    res = {}
    for (b, m), d in g.groupby(["book", "market"]):
        if m != "total":
            continue
        d = d.merge(gm, on="game_id").dropna(subset=["home_score"])
        d["pts"] = d.home_score + d.away_score
        d["move"] = d.close_line_a - d.open_line_a
        up, dn = d[d.move >= 1], d[d.move <= -1]
        res[f"{b}_total"] = {"games": len(d), "moved_up_1plus": len(up), "up_over_open": float((up.pts > up.open_line_a).mean()) if len(up) else None,
                             "up_over_close": float((up.pts > up.close_line_a).mean()) if len(up) else None,
                             "moved_down_1plus": len(dn), "down_under_open": float((dn.pts < dn.open_line_a).mean()) if len(dn) else None,
                             "down_under_close": float((dn.pts < dn.close_line_a).mean()) if len(dn) else None}
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/tmp/bt")
    ap.add_argument("--out", default="/tmp/bt/out")
    a = ap.parse_args()
    res = {"targets": targets(a.out), "blitz": blitz(a.data, a.out), "backup_qb": backup_qb(a.out),
           "prop_line_moves_2026": line_moves(a.out), "game_total_moves_2026": game_lines(a.data)}
    json.dump(res, open(f"{a.out}/context.json", "w"), indent=1, default=float)
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
