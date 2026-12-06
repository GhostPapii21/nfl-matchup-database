"""Missed-upside decomposition (Priority 7). No parameter is tuned here: every model setting comes from fit_r3.json (2025),
the round-1 fit, or the stored sim_v7 feed. The CAR-TB players are only used to SELECT rows to report.

For each player-game we place the realized value of every pipeline stage inside the model's own pregame distribution
(PIT = P(model <= actual), with half the mass at ties). A stage with PIT >= 0.95 is called a stage miss:
  team volume   team targets (receivers) / team designed runs (backs)
  allocation    player targets | actual team targets (receivers); carries | actual team runs (backs)
  depth         realized aDOT vs the pregame shrunk aDOT (reported as a z-score, not a PIT; aDOT has no sim draw)
  catch         receptions | actual targets
  yardage       yards | actual catches (receivers) or actual carries (backs)
  script        realized team margin vs the pregame spread (sigma = round-2 sigma_pre2024)
  personnel     teammates the pregame window counted on who did not play (listed, not scored)
Then the same table is computed for every 2024 wk10-18 row (second-look block) and summarised: for rows that beat their
P90, which stage carried the miss.

  PYTHONPATH=. python3 research/eq_wx_tiers_r3_2026-12-02/upside_diagnostic.py
"""
from __future__ import annotations

import json
import os
import sys

import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import run_r3 as R  # noqa: E402
from engines.equations import common as CM, eq_w as W, eq_x as X, eq_w2 as W2, eq_w3 as W3, eq_x3 as X3  # noqa: E402

N = 4000
CASE = {"game_id": "2026_12_CAR_TB", "season": 2026, "week": 12,
        "players": ["Jalen Coker", "Emeka Egbuka", "Tetairoa McMillan", "Chuba Hubbard", "Bucky Irving"]}


def pit(draws, y):
    d = np.asarray(draws, float)
    return float(np.mean(d < y) + 0.5 * np.mean(d == y))


def realized(pbp, gid, team):
    P = pbp[(pbp.game_id == gid) & (pbp.posteam == team)]
    T = W.targets_frame(P)
    C = X.carries_frame(P)
    return T, C


def team_candidates_from_pbp(pbp, gid, team, kind):
    """Case games outside the stored walk-forward rows: candidates = the team's players in the pregame window
    (latest team) with a target/carry in the last 3 team games, plus anyone who played (so the actual player exists)."""
    T, C = realized(pbp, gid, team)
    pos = CM.positions()
    if kind == "rec":
        ids = set(T.receiver_player_id)
        return sorted(p for p in ids if pos.get(p) in ("WR", "TE", "RB", "FB"))
    return sorted(p for p in set(C.rusher_player_id) if pos.get(p) in ("RB", "FB"))


def stage_rows_w(st, cfg, var, gid, team, cands, pbp):
    opp, spread, total = R.game_env(gid, team)
    P = R.wparams(cfg, var)
    o, script = R.sim_w_team(R.seed("diag", gid, team, var), N, st, cands, team, opp, total, spread, P)
    T, _ = realized(pbp, gid, team)
    TT_act = len(T)
    tiers = R.w_tiers(st, cands)
    g = CM.load_games().set_index("game_id").loc[gid]
    margin = (g.result if team == g.home_team else -g.result)
    rows = []
    rng = np.random.default_rng(7)
    for p in cands:
        tp = T[T.receiver_player_id == p]
        t_act, c_act, y_act = len(tp), int(tp.rec.sum()), float(tp.yds.sum())
        tier, sh, pos, adot = tiers[p]
        # allocation | actual team targets: rescale the joint draw's player share to the realized team volume
        share_draw = o[p]["targets"] / np.maximum(o["_team_targets"], 1)
        alloc = rng.binomial(TT_act, np.clip(share_draw, 0, 1))
        d = st["ww"].base.player(p)
        d = dict(d, pos=pos, adot=adot)
        cr = W2.player_cr(st["ww"], p, d, P["alpha1"])
        nu = P["sigma_nu"] * rng.standard_normal(N)
        catch = W2.catches_nu(rng, np.full(N, t_act), cr, nu)
        yds = st["law"].draw(rng, np.full(N, c_act), p, pos, adot, nu, P["lam"][tier], P["alpha2"], P["family"]) if not P.get("wholeplay") \
            else W.yards_wholeplay(rng, np.full(N, c_act), st["ww"].base, p, d)
        adot_act = float(tp.ay.mean()) if t_act else np.nan
        rows.append(dict(game_id=gid, team=team, player_id=p, kind="rec", var=var, tier=tier, actual=y_act,
                         P50=float(np.median(o[p]["yds"])), P90=float(np.quantile(o[p]["yds"], .9)), pit_final=pit(o[p]["yds"], y_act),
                         pit_team_volume=pit(o["_team_targets"], TT_act), team_vol_act=TT_act, team_vol_p50=float(np.median(o["_team_targets"])),
                         pit_allocation=pit(alloc, t_act), targets_act=t_act, targets_p50=float(np.median(o[p]["targets"])),
                         depth_z=(adot_act - adot) / 4.0 if t_act else np.nan, adot_act=adot_act, adot_pre=adot,
                         pit_catch=pit(catch, c_act) if t_act else np.nan, rec_act=c_act,
                         pit_yardage=pit(yds, y_act) if c_act else np.nan,
                         script_z=(margin - spread) / R.SIGMA if spread == spread else np.nan, margin=margin, spread=spread))
    return rows


def stage_rows_x(st, cfg, var, gid, team, cands, pbp):
    opp, spread, total = R.game_env(gid, team)
    P = R.xparams(cfg, var)
    o = R.sim_x_team(R.seed("diag", gid, team, var), N, st, cands, team, spread, total, P)
    _, C = realized(pbp, gid, team)
    TR_act = len(C)
    g = CM.load_games().set_index("game_id").loc[gid]
    margin = (g.result if team == g.home_team else -g.result)
    rng = np.random.default_rng(8)
    rows = []
    for p in cands:
        cp = C[C.rusher_player_id == p]
        c_act, y_act = len(cp), float(cp.yards_gained.sum())
        share_draw = o[p]["carries"] / np.maximum(o["_runs"], 1)
        alloc = rng.binomial(TR_act, np.clip(share_draw, 0, 1))
        ts = st["ts"]
        pi = ts.pexp(p) if P["prior"] == "tier" else (float(ts.T.pexp_global[p]) if p in ts.T.index else ts.lg_pexp)
        eta = rng.normal(0, P["sigma_eta"], N) if P["sigma_eta"] > 0 else np.zeros(N)
        eps = rng.normal(0, P["s_eps"], N) if P["s_eps"] > 0 else np.zeros(N)
        yds = st["rl"].draw(rng, np.full(N, c_act), p, pi, eta, eps, 0.0) if P["law"] == "mix" else \
            X.rush_yards(rng, np.full(N, c_act), st["xs"].base, p, R.R1CFG["X"]["s_game"])
        expl_act = int((cp.yards_gained > 12).sum())
        rows.append(dict(game_id=gid, team=team, player_id=p, kind="rush", var=var, tier=o[p]["tier"], actual=y_act,
                         P50=float(np.median(o[p]["yds"])), P90=float(np.quantile(o[p]["yds"], .9)), pit_final=pit(o[p]["yds"], y_act),
                         pit_team_volume=pit(o["_runs"], TR_act), team_vol_act=TR_act, team_vol_p50=float(np.median(o["_runs"])),
                         pit_allocation=pit(alloc, c_act), carries_act=c_act, carries_p50=float(np.median(o[p]["carries"])),
                         pit_yardage=pit(yds, y_act) if c_act else np.nan, explosive_runs_act=expl_act,
                         pexp_pre=pi, script_z=(margin - spread) / R.SIGMA if spread == spread else np.nan, margin=margin, spread=spread))
    return rows


def miss_source(r):
    if r["pit_final"] < 0.9:
        return "no miss (actual below P90)"
    st = [("team volume", r.get("pit_team_volume")), ("allocation", r.get("pit_allocation")), ("catch", r.get("pit_catch")),
          ("yardage", r.get("pit_yardage"))]
    st = [(k, v) for k, v in st if v == v and v is not None]
    hits = [k for k, v in st if v >= 0.95]
    return " + ".join(hits) if hits else "diffuse (no single stage >= P95)"


def case_study(cfg):
    pbp = CM.load_pbp()
    gid, season, week = CASE["game_id"], CASE["season"], CASE["week"]
    st = R.states(season, week)
    names = pd.read_parquet(os.path.join(CM.REPO, CM.PLAYERS_FILE), columns=["gsis_id", "display_name"])
    want = set(names[names.display_name.isin(CASE["players"])].gsis_id)
    nm = dict(zip(names.gsis_id, names.display_name))
    rows = []
    g = CM.load_games().set_index("game_id").loc[gid]
    for team in (g.home_team, g.away_team):
        cw = team_candidates_from_pbp(pbp, gid, team, "rec")
        cx = team_candidates_from_pbp(pbp, gid, team, "rush")
        for v in ("U", "T", "TH", "TH_wholeplay"):
            rows += [r for r in stage_rows_w(st, cfg, v, gid, team, cw, pbp) if r["player_id"] in want]
        for v in ("U", "T", "TH", "TH_r1law"):
            rows += [r for r in stage_rows_x(st, cfg, v, gid, team, cx, pbp) if r["player_id"] in want]
    df = pd.DataFrame(rows)
    df["player"] = df.player_id.map(nm)
    df["miss_source"] = [miss_source(r) for r in df.to_dict("records")]
    # sim_v7 mc (the stored pregame feed; final PIT only, its stages are not exposed)
    feed = json.load(open(os.path.join(CM.REPO, "dashboard", "engine_feed", f"{gid}.json")))
    mc = []
    for p in feed["players"]:
        if p["player_id"] in want:
            for mk in ("rec_yds", "rush_yds", "targets", "rush_att"):
                e = (p["markets"].get(mk) or {}).get("sim_v7_mc")
                if e:
                    mc.append(dict(player=p["player"], market=mk, P50=e["median"], P90=e["p90"]))
    # personnel: teammates in the pregame window (>= 3 of last 8 games with a target/carry) who did not play
    ts = st["ts"].T
    pers = {}
    for team in (g.home_team, g.away_team):
        T, C = realized(pbp, gid, team)
        played = set(T.receiver_player_id) | set(C.rusher_player_id)
        reg = ts[(ts.team == team) & (ts.g >= 3) & ((ts.t + ts.c) >= 10)]
        pers[team] = [nm.get(p, p) for p in reg.index if p not in played]
    return df, mc, pers


def block_summary(cfg, block="indep"):
    pbp = CM.load_pbp()
    season = R.SEASON[block]
    rec, rush = R1rows(block)
    bt = R.bt_frame_cached(block)
    rows = []
    for wk in sorted(set(rec.week)):
        st = R.states(season, wk)
        for (gid, team), rr in rec[rec.week == wk].groupby(["game_id", "team"]):
            want = set(rr.player_id)
            rows += [r for r in stage_rows_w(st, cfg, "TH", gid, team, R.candidates(bt, gid, team, "rec"), pbp) if r["player_id"] in want]
        for (gid, team), rr in rush[rush.week == wk].groupby(["game_id", "team"]):
            want = set(rr.player_id)
            rows += [r for r in stage_rows_x(st, cfg, "TH", gid, team, R.candidates(bt, gid, team, "rush"), pbp) if r["player_id"] in want]
    df = pd.DataFrame(rows)
    df["miss_source"] = [miss_source(r) for r in df.to_dict("records")]
    out = {}
    for k, g in df.groupby("kind"):
        big = g[g.pit_final >= 0.9]
        out[k] = {"n_rows": int(len(g)), "n_above_P90": int(len(big)), "share_above_P90": round(float(len(big) / len(g)), 4),
                  "miss_source_counts": big.miss_source.value_counts().to_dict(),
                  "stage_P95_rate_among_misses": {s: round(float((big[f"pit_{s}"] >= 0.95).mean()), 3) for s in
                                                  ("team_volume", "allocation", "catch", "yardage") if f"pit_{s}" in big and big[f"pit_{s}"].notna().any()},
                  "stage_P95_rate_all_rows": {s: round(float((g[f"pit_{s}"] >= 0.95).mean()), 3) for s in
                                              ("team_volume", "allocation", "catch", "yardage") if f"pit_{s}" in g and g[f"pit_{s}"].notna().any()},
                  "script_z_mean_misses": round(float(big.script_z.mean()), 3), "script_z_mean_all": round(float(g.script_z.mean()), 3),
                  "by_tier_share_above_P90": g.groupby("tier").pit_final.apply(lambda x: round(float((x >= 0.9).mean()), 3)).to_dict()}
    return df, out


def R1rows(block):
    return R.R1.load_rows(block)


if __name__ == "__main__":
    cfg = json.load(open(R.FIT_FILE))
    df, mc, pers = case_study(cfg)
    df.to_csv(os.path.join(HERE, "upside_car_tb.csv"), index=False)
    bdf, bsum = block_summary(cfg)
    bdf.to_csv(os.path.join(CM.REPO, "runs", "eq_wx_r3", "upside_block_2024.csv"), index=False)
    json.dump({"case": CASE, "label_block": R.LABEL["indep"], "rule": "stage miss = stage PIT >= 0.95; final miss = actual above model P90",
               "case_rows": df.to_dict("records"), "sim_v7_mc_feed": mc, "personnel_not_playing": pers, "block_2024_TH": bsum},
              open(os.path.join(HERE, "upside_diagnostic.json"), "w"), indent=1, default=float)
    cols = ["player", "kind", "var", "tier", "actual", "P50", "P90", "pit_final", "pit_team_volume", "pit_allocation", "pit_catch", "pit_yardage", "depth_z", "script_z", "miss_source"]
    print(df[cols].to_string())
    print(json.dumps(bsum, indent=1))
    print(pers)
