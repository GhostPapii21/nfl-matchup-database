"""Mean projections + pre-game breakout edge layer, with a point-in-time component ablation (Rico 2026-12-16 ~05Z).

    python -m engines.matchup12.edge_layer --out research/matchup12_edge_layer          # ablation + backtest table
    python -m engines.matchup12.edge_layer --live-week 15 --out runs/matchup12/edge_2026_wk15

Output per candidate player:
  base_mean_*          expected rec yds, rush yds, receptions, carries, PPR (ridge on usage + opportunity model,
                       fit on weeks before the game). Kept as-is; the edge layer never edits them.
  breakout_edge_score  logit(P breakout | usage + edge components) - logit(P breakout | usage only): how much the
                       pre-game components move this player's breakout odds. Components:
    market_edge        implied team total (total/2 + spread/2 for this team), win probability, and the FanDuel
                       pre-kickoff rec + rush yards line vs the player's last-7 average (only quotes with
                       snapshot_utc < kickoff_utc; weeks with no saved quotes -> has_prop = 0)
    drive_starve_lift  opposing offense 3-and-out rate, 3rd-down conversion rate, plays per drive (weeks before)
    def_injury_boost   opposing defensive regulars (>= 50% snaps, last 3 games) listed Out / Doubtful on that week's
                       injury report: secondary for WR/TE, front seven (DL + LB) for RB; LB also for checkdown targets
    alignment_match    player lane profile vs the defense's allowance to his position in that lane: receivers =
                       outside (L/R) vs middle lane yards per target allowed to WR/TE/RB; RBs = run direction
                       (left/middle/right) x yards per carry allowed + checkdown share x YPT allowed to RBs.
                       Pre-snap alignment (slot / wide / inline) is not in any free 2026 source; lane is the stand-in.
projection_ready = false and production_weight = 0.0 on every row until a component clears the gate in both seasons
and Rico signs off.

Gate per component (plain walk-forward, weeks 9-end, identical splits, usage-only baseline):
  keep                   more top-10 hits AND PPR RMSE not worse in both 2025 and 2026, and the 2025 or 2026 hit CI
                         lower bound >= 0
  reject                 fewer hits in both seasons, or RMSE worse in both
  insufficient_evidence  anything else (mixed signs, or too few rows with data)
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
import pandas as pd

from postgame_review import pbp_log

from . import audit as A, context, data, features as F, grid, model as M, usage
from . import volume_efficiency as V

FLAGS = {"projection_ready": False, "production_weight": 0.0}
COMP = {
    "market_edge": ["implied_tt", "wp_pre", "prop_yds_line", "prop_vs_base", "has_prop"],
    "drive_starve_lift": ["opp_three_out_rel", "opp_3d_conv_rel", "opp_ppd_rel"],
    "def_injury_boost": ["dib_secondary", "dib_front", "dib_lb_checkdown"],
    "alignment_match": ["align_match"],
}
MEAN_TARGETS = {"rec_yds": "rec_yds", "rush_yds": "rush_yds", "receptions": "rec", "carries": "carries_game",
                "ppr": "ppr"}


# ------------------------------------------------------------------ market: pre-kickoff prop lines
def last_pre_kickoff(q: pd.DataFrame) -> pd.DataFrame:
    """Latest quote per game / player / market with snapshot_utc strictly before kickoff_utc."""
    ts = pd.to_datetime(q.snapshot_utc, utc=True, format="mixed")
    ko = pd.to_datetime(q.kickoff_utc, utc=True, format="mixed")
    q = q[ts < ko].assign(_ts=ts[ts < ko])
    return q.sort_values("_ts").groupby(["game_id", "player", "market"]).tail(1).drop(columns="_ts")


def props(season: int) -> pd.DataFrame:
    q = pd.read_csv(os.path.join(data.REPO, "data/odds_history/clean/quotes_props.csv.gz"),
                    usecols=["game_id", "season", "week", "kickoff_utc", "book", "market", "player", "selection",
                             "line", "alt", "snapshot_utc", "pregame"])
    q = q[(q.season == season) & (q.book == "fanduel") & (q.alt == False) & (q.selection == "over")
          & q.market.isin(["player_receiving_yards", "player_rushing_yards"])]
    q = last_pre_kickoff(q)
    w = q.pivot_table(index=["game_id", "player"], columns="market", values="line").reset_index()
    w.columns.name = None
    return w.rename(columns={"player_receiving_yards": "rec_line", "player_rushing_yards": "rush_line"})


def kickoffs(season: int) -> dict:
    g = pd.read_csv(os.path.join(data.REPO, "data/historical/nflverse/games.csv"),
                    usecols=["game_id", "season", "gameday", "gametime"])
    g = g[g.season == season]
    ko = pd.to_datetime(g.gameday + " " + g.gametime.fillna("13:00")).dt.tz_localize("America/New_York")
    return dict(zip(g.game_id, ko.dt.tz_convert("UTC")))


def live_props(season: int, week: int) -> pd.DataFrame:
    """FanDuel main rec / rush yards Over lines from pregame/direct_lines for a coming week, kept only when the file
    was retrieved before that game's kickoff. Games whose props are not posted yet get no rows (has_prop = 0)."""
    import glob
    ko, rows = kickoffs(season), []
    for f in glob.glob(os.path.join(data.REPO, f"pregame/direct_lines/{season}_{week:02d}_*.json")):
        d = json.load(open(f))
        if d["game_id"] in ko and pd.Timestamp(d["retrieved_utc"]) >= ko[d["game_id"]]:
            continue                                                # data_timestamp must be < kickoff
        for r in d["rows"]:
            if r.get("book") == "fanduel" and r.get("side") == "Over" and r.get("market") in (
                    "receiving_yards", "rushing_yards"):
                rows.append({"game_id": d["game_id"], "player": r["player"],
                             "market": "rec_line" if r["market"] == "receiving_yards" else "rush_line",
                             "line": r["line"], "retrieved_utc": d["retrieved_utc"]})
    if not rows:
        return pd.DataFrame(columns=["game_id", "player", "rec_line", "rush_line"])
    w = pd.DataFrame(rows).pivot_table(index=["game_id", "player"], columns="market", values="line").reset_index()
    w.columns.name = None
    for c in ("rec_line", "rush_line"):
        if c not in w:
            w[c] = np.nan
    return w


def _norm(n):
    return "".join(ch for ch in str(n).lower().replace(" jr.", "").replace(" sr.", "").replace(" iii", "")
                   .replace(" ii", "") if ch.isalnum())


def attach_props(d: pd.DataFrame, season: int, live_week: int | None = None,
                 lines: pd.DataFrame | None = None) -> pd.DataFrame:
    """lines: optional wide table (game_id, player, rec_line, rush_line), e.g. line_history.wide(last_prekick(s))."""
    pr = lines.copy() if lines is not None else live_props(season, live_week) if live_week else props(season)
    pr["key"] = pr.game_id + "|" + pr.player.map(_norm)
    pr = pr.drop_duplicates("key")
    d = d.copy()
    d["key"] = d.game_id + "|" + d["name"].map(_norm)
    d = d.merge(pr[["key", "rec_line", "rush_line"]], on="key", how="left").drop(columns="key")
    pg = usage.player_games(season)
    roll = {}
    for pid, g in pg.groupby("player_id"):
        g = g.sort_values("week")
        roll[pid] = g
    base = []
    for pid, w in zip(d.player_id, d.week):
        g = roll.get(pid)
        h = g[g.week < w].tail(7) if g is not None else None
        base.append(float((h.rec_yds + h.rush_yds).mean()) if h is not None and len(h) else np.nan)
    d["yds_l7"] = base
    line = d.rec_line.fillna(0) + d.rush_line.fillna(0)
    d["has_prop"] = (d.rec_line.notna() | d.rush_line.notna()).astype(int)
    d["prop_yds_line"] = np.where(d.has_prop == 1, line, d.yds_l7.fillna(0))
    d["prop_vs_base"] = np.where(d.has_prop == 1, line / d.yds_l7.clip(lower=5).fillna(5), 1.0)
    return d


# ------------------------------------------------------------------ drive starve
def drive_table(season: int) -> pd.DataFrame:
    cols = ["game_id", "week", "season_type", "posteam", "down", "third_down_converted", "third_down_failed",
            "fixed_drive", "play_type"]
    p = pbp_log.load_season(season, columns=cols)
    p = p[(p.season_type == "REG") & p.posteam.notna()]
    third = p[p.down == 3].groupby(["week", "posteam"]).agg(conv=("third_down_converted", "sum"),
                                                          fail=("third_down_failed", "sum")).reset_index()
    dr = context.drives(season)
    dr = dr.assign(t=((dr.fd == 0) & (dr.plays <= 3)).astype(int))
    ppd = dr.groupby(["week", "posteam"]).agg(plays=("plays", "sum"), drives=("plays", "size"),
                                              tao=("t", "sum")).reset_index()
    return third.merge(ppd, on=["week", "posteam"], how="outer").fillna(0)


def drive_feats(tab: pd.DataFrame, team: str, week: int, n=7) -> dict:
    h = tab[tab.week < week]
    lg = h[["conv", "fail", "plays", "drives", "tao"]].sum()
    x = h[h.posteam == team].sort_values("week").tail(n)[["conv", "fail", "plays", "drives", "tao"]].sum()
    r = lambda a, b: a / b if b else np.nan
    return {"opp_3d_conv_rel": r(x.conv, x.conv + x.fail) - r(lg.conv, lg.conv + lg.fail),
            "opp_ppd_rel": r(x.plays, x.drives) - r(lg.plays, lg.drives),
            "opp_three_out_rel": r(x.tao, x.drives) - r(lg.tao, lg.drives)}


# ------------------------------------------------------------------ defensive injuries from the report
def def_injury(season: int, defteam: str, week: int) -> dict:
    s = context._snaps_all(season)
    weeks = data.last_n_weeks(season, defteam, week, 3)
    reg = context._regulars(s, defteam, weeks, "defense")
    idmap = data.roster(season).dropna(subset=["pfr_id"]).drop_duplicates("pfr_id").set_index("pfr_id").gsis_id
    reg = reg.assign(gsis=reg.index.map(idmap))
    inj = context.injuries(season)
    inj = inj[(inj.week == week) & (inj.team == defteam) & inj.report_status.isin(["Out", "Doubtful"])]
    gone = reg[reg.gsis.isin(set(inj.gsis_id)) | reg["name"].isin(set(inj.full_name))]
    u = {k: float(gone.loc[np.array([context._unit(p) == k for p in gone.pos], dtype=bool)].pct.sum())
         for k in ("DL", "LB", "DB")}
    return {"rep_def_out_DB": u["DB"], "rep_def_out_front": u["DL"] + u["LB"], "rep_def_out_LB": u["LB"],
            "rep_def_out_names": "; ".join(f"{r['name']} ({r['pos']})" for _, r in gone.iterrows())}


# ------------------------------------------------------------------ lane alignment match
def lane_allowance(season: int, week: int):
    t = grid._t(season)
    t = t[t.week < week].copy()
    pos = data.positions(season)
    t["pos"] = t.receiver_player_id.map(pos)
    t["lane"] = t.zone % 3
    lg = t.groupby(["pos", "lane"]).yds.mean()
    g = t.groupby(["defteam", "pos", "lane"]).yds.agg(["sum", "size"])
    p = data.pbp(season)
    ru = p[(p.week < week) & (p.rush_attempt == 1) & (p.qb_scramble == 0)].copy()
    lane_map = {"left": 0, "middle": 1, "right": 2}
    cols = pbp_log.load_season(season, columns=["game_id", "play_id", "run_location"])
    ru = ru.merge(cols, on=["game_id", "play_id"], how="left")
    ru["lane"] = ru.run_location.map(lane_map)
    ru = ru.dropna(subset=["lane"])
    rlg = ru.groupby("lane").rushing_yards.mean()
    rg = ru.groupby(["defteam", "lane"]).rushing_yards.agg(["sum", "size"])
    rmix = ru.groupby(["rusher_player_id", "lane"]).size().unstack(fill_value=0)
    return t, lg, g, rlg, rg, rmix


def align_score(pid, pos, prof, dfn, la, checkdown_share, carry_share):
    t, lg, g, rlg, rg, rmix = la
    k = 30.0

    def rel_pass(p, lane):
        base = lg.get((p, lane), np.nan)
        if not np.isfinite(base) or base <= 0:
            return 1.0
        s, n = (g.loc[(dfn, p, lane)] if (dfn, p, lane) in g.index else (0.0, 0))
        return float((s + k * base) / (n + k) / base)

    lanes = np.array([prof[[l, l + 3, l + 6, l + 9]].sum() for l in range(3)])     # L, M, R shares
    lanes = lanes / max(lanes.sum(), 1e-9)
    rec = float(sum(lanes[l] * rel_pass(pos, l) for l in range(3)))
    if pos != "RB":
        return rec
    mix = rmix.loc[pid].values.astype(float) if pid in rmix.index else np.ones(3)
    mix = (mix + 5) / (mix.sum() + 15)

    def rel_run(l):
        base = rlg.get(l, np.nan)
        s, n = (rg.loc[(dfn, l)] if (dfn, l) in rg.index else (0.0, 0))
        return float((s + 40 * base) / (n + 40) / base)

    run = float(sum(mix[l] * rel_run(l) for l in range(3)))
    w_run = carry_share / max(carry_share + checkdown_share, 1e-6) if (carry_share + checkdown_share) > 0 else 0.5
    return w_run * run + (1 - w_run) * rec


# ------------------------------------------------------------------ assemble
def add_components(d: pd.DataFrame, season: int, live_week: int | None = None) -> pd.DataFrame:
    d = attach_props(d, season, live_week)
    dt = drive_table(season)
    rows = []
    for (w, opp), g in d.groupby(["week", "opp"]):
        df_ = drive_feats(dt, opp, w)
        di = def_injury(season, opp, w)
        rows.append({"week": w, "opp": opp, **df_, **di})
    c = pd.DataFrame(rows)
    d = d.drop(columns=[x for x in ("opp_three_out_rel",) if x in d.columns]).merge(c, on=["week", "opp"], how="left")
    rec = d.pos.isin(["WR", "TE"]).astype(int)
    d["dib_secondary"] = d.rep_def_out_DB * rec
    d["dib_front"] = d.rep_def_out_front * d.is_rb
    d["dib_lb_checkdown"] = d.rep_def_out_LB * d.checkdown_rate_l7.fillna(0)
    al = []
    for w, g in d.groupby("week"):
        la = lane_allowance(season, w)
        prof = grid.player_profiles(season, w)
        lgp = prof[[f"p{z}" for z in range(grid.NZ)]].mean()
        for i, r in g.iterrows():
            pr = prof.loc[r.player_id, [f"p{z}" for z in range(grid.NZ)]] if r.player_id in prof.index else lgp
            al.append((i, align_score(r.player_id, r.pos, pr.values, r.opp, la, r.tgt_share_l7 or 0,
                                      r.carry_share_l7 or 0)))
    s = pd.Series(dict(al))
    d["align_match"] = s.reindex(d.index).values
    return d


def kept_components(path=None) -> list[str]:
    """Components the last ablation marked keep (default market_edge if no ablation file yet)."""
    f = path or os.path.join(data.REPO, "research/matchup12_edge_layer/edge_ablation.json")
    if os.path.exists(f):
        v = json.load(open(f))["verdicts"]
        return [c for c in COMP if v.get(c) == "keep"]
    return ["market_edge"]


def edge_columns(tr: pd.DataFrame, te: pd.DataFrame, kept: list[str]) -> pd.DataFrame:
    """p_breakout_usage, p_breakout_edge (usage + kept components), breakout_edge_score, and edge_<component> for
    every component on its own (logit shift vs usage) so the card shows what each one would have said."""
    out = pd.DataFrame(index=te.index)
    pb = M.predict(M.fit(tr, F.BASE), te).p_breakout
    feats = F.BASE + sum((COMP[c] for c in kept), [])
    pf = M.predict(M.fit(tr, feats), te).p_breakout if kept else pb
    out["p_breakout_usage"], out["p_breakout_edge"] = pb, pf
    out["breakout_edge_score"] = _logit(pf) - _logit(pb)
    for c, f in COMP.items():
        out[f"edge_{c}"] = _logit(M.predict(M.fit(tr, F.BASE + f), te).p_breakout) - _logit(pb)
    out["edge_components_used"] = "+".join(kept) or "none"
    return out


def _features(season, end):
    from .loop import Loop
    return Loop(season).features(range(3, end + 1)).reset_index(drop=True)


def base_means(tr: pd.DataFrame, te: pd.DataFrame) -> pd.DataFrame:
    feats = F.BASE + V.VOL
    out = pd.DataFrame(index=te.index)
    for name, col in MEAN_TARGETS.items():
        X, mu, sd = M.matrix(tr, feats)
        b = M.fit_ridge(X, tr[col].fillna(0).values.astype(float))
        Xt, _, _ = M.matrix(te, feats, mu, sd)
        out[f"base_mean_{name}"] = np.clip(b["b0"] + Xt @ np.asarray(b["w"]), 0, None)
    return out


def _logit(p):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def default_steps():
    champ = V.VOL + V.EFF
    add = lambda f: champ + [x for x in f if x not in champ]
    st = {"usage_baseline": []} | dict(COMP) | {"all_four": sum(COMP.values(), [])}
    # diagnostics: which half of market_edge carries it, and each component on top of the current loop champion
    st |= {"market_lines_only": ["implied_tt", "wp_pre"], "market_props_only": ["prop_yds_line", "prop_vs_base",
                                                                                 "has_prop"],
           "champion": champ} | {f"champion+{c}": add(f) for c, f in COMP.items()} | {
        "champion+all_four": add(sum(COMP.values(), []))}
    return st


def ablation(d: pd.DataFrame, weeks, k=10, steps=None):
    res, preds = {}, {}
    steps = steps or default_steps()
    for name, extra in steps.items():
        rows, pr = [], []
        for w in weeks:
            tr, te = d[d.week < w], d[d.week == w]
            p = M.predict(M.fit(tr, F.BASE + extra), te)
            sc = M.score_week(te, p, k)
            x = te.join(p)
            x["rank"] = x.p_breakout.rank(ascending=False, method="first")
            sc["wr_missed_out20"] = int(((x.breakout == 1) & (x["rank"] > 20) & (x.pos == "WR")).sum())
            sc["rb_missed_out20"] = int(((x.breakout == 1) & (x["rank"] > 20) & (x.pos == "RB")).sum())
            rows.append({"week": w, **sc})
            pr.append(x)
        res[name] = pd.DataFrame(rows)
        preds[name] = pd.concat(pr)
    return res, preds


def summarize(res):
    base = res["usage_baseline"]
    out = {}
    for n, w in res.items():
        m = base.merge(w, on="week", suffixes=("_b", ""))
        dh = (m.hits - m.hits_b).values
        out[n] = {"hits": int(w.hits.sum()), "calls": int(10 * len(w)),
                  "top10_precision": round(float(w.hits.sum() / (10 * len(w))), 3),
                  "hits_vs_usage": int(dh.sum()), "ci95": A.boot_ci(dh),
                  "wr_missed_outside_top20": int(w.wr_missed_out20.sum()),
                  "rb_missed_outside_top20": int(w.rb_missed_out20.sum()),
                  "weekly_ppr_rmse": [round(v, 3) for v in w.rmse], "ppr_rmse": round(float(w.rmse.mean()), 4),
                  "weekly_hits": w.hits.tolist()}
    return out


def verdicts(summ: dict, base="usage_baseline", prefix="") -> dict:
    v = {}
    for c in list(COMP) + ["all_four"]:
        s25, s26 = summ[2025][prefix + c], summ[2026][prefix + c]
        b25, b26 = summ[2025][base], summ[2026][base]
        if base != "usage_baseline":
            s25 = {**s25, "hits_vs_usage": s25["hits"] - b25["hits"]}
            s26 = {**s26, "hits_vs_usage": s26["hits"] - b26["hits"]}
        up = [s25["hits_vs_usage"] > 0, s26["hits_vs_usage"] > 0]
        rm_ok = [s25["ppr_rmse"] <= b25["ppr_rmse"], s26["ppr_rmse"] <= b26["ppr_rmse"]]
        ci_ok = base != "usage_baseline" or s25["ci95"][0] >= 0 or s26["ci95"][0] >= 0
        if all(up) and all(rm_ok) and ci_ok:
            v[c] = "keep"
        elif (s25["hits_vs_usage"] < 0 and s26["hits_vs_usage"] < 0) or not any(rm_ok):
            v[c] = "reject"
        else:
            v[c] = "insufficient_evidence"
    return v


def run(out):
    os.makedirs(out, exist_ok=True)
    summ, dd = {}, {}
    for season, end in ((2025, 18), (2026, 14)):
        d = add_components(_features(season, end), season)
        dd[season] = d
        res, preds = ablation(d, list(range(9, end + 1)))
        summ[season] = summarize(res)
        cov = {"prop_rows_with_line": float(d.has_prop.mean()),
               "def_injury_rows_nonzero": float(((d.dib_secondary + d.dib_front) > 0).mean())}
        summ[season]["_coverage"] = cov
        # backtest output table: base means + edge score (all four here; per-component columns too), research only
        tab = []
        for w in range(9, end + 1):
            tr, te = d[d.week < w], d[d.week == w]
            bm = base_means(tr, te)
            x = te[["season", "week", "game_id", "team", "opp", "player_id", "name", "pos", "ppr", "rec_yds",
                    "rush_yds", "breakout"]].join(bm).join(edge_columns(tr, te, list(COMP)))
            tab.append(x)
        t = pd.concat(tab).assign(**FLAGS)
        t.to_csv(os.path.join(out, f"edge_backtest_{season}.csv"), index=False)
        rm = {c: round(float(np.sqrt(((t[f"base_mean_{c}"] - t[col].fillna(0)) ** 2).mean())), 3)
              for c, col in (("ppr", "ppr"), ("rec_yds", "rec_yds"), ("rush_yds", "rush_yds"))}
        summ[season]["_base_mean_rmse"] = rm
    v = verdicts(summ)
    vc = verdicts(summ, base="champion", prefix="champion+")
    res = {"flags": FLAGS, "milestones": {"first": "27/60 (45%)", "target": ">= 38/60 (62%)"},
           "components": COMP, "verdicts": v,
           "verdicts_on_top_of_champion_no_ci": vc,
           "gate": "keep = more top-10 hits AND PPR RMSE not worse in both seasons AND one season's 95% CI on extra hits "
                   ">= 0; reject = fewer hits in both or RMSE worse in both; else insufficient_evidence. Champion "
                   "verdicts use the same rule without the CI test (no paired CI vs champion computed).",
           "prop_timing": "2025 FanDuel lines are captures ~12 min before kickoff (after inactives); 2026 are 6-37 h "
                          "before. Only snapshot_utc < kickoff_utc is used.",
           "seasons": summ}
    json.dump(res, open(os.path.join(out, "edge_ablation.json"), "w"), indent=1, default=float)
    return res


def live(season: int, week: int, out: str, weather=None):
    """Week `week` card: base means + breakout_edge_score (all four components, research only)."""
    from .loop import Loop
    lp = Loop(season)
    end = week - 1
    hist = add_components(_features(season, end), season)
    df = F.build_week(season, week, lp.p, live=True, weather=weather)
    df = V.live(df, season, week)
    df = add_components(df, season, live_week=week)
    bm = base_means(hist, df)
    x = df[["week", "game_id", "team", "opp", "player_id", "name", "pos"] + sum(COMP.values(), []) +
           ["rec_line", "rush_line", "rep_def_out_names"]].join(bm).join(edge_columns(hist, df, kept_components()))
    x = x.assign(**FLAGS).sort_values("p_breakout_edge", ascending=False)
    os.makedirs(out, exist_ok=True)
    x.to_csv(os.path.join(out, f"edge_card_wk{week:02d}.csv"), index=False)
    return x


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(data.REPO, "research/matchup12_edge_layer"))
    ap.add_argument("--live-week", type=int)
    a = ap.parse_args(argv)
    if a.live_week:
        x = live(2026, a.live_week, a.out)
        print(x.head(15)[["name", "pos", "team", "opp", "base_mean_ppr", "p_breakout_usage", "p_breakout_edge",
                          "breakout_edge_score"]].to_string(index=False))
        return
    r = run(a.out)
    for s in (2025, 2026):
        print(f"== {s}", r["seasons"][s]["_coverage"], r["seasons"][s]["_base_mean_rmse"])
        for n, x in r["seasons"][s].items():
            if n.startswith("_"):
                continue
            print(f"  {n:30s} {x['hits']}/{x['calls']} ({x['top10_precision']:.1%}) d={x['hits_vs_usage']:+d} CI {x['ci95']} "
                  f"WR miss>20 {x['wr_missed_outside_top20']} RB miss>20 {x['rb_missed_outside_top20']} rmse {x['ppr_rmse']}")
    print("verdicts:", r["verdicts"])
    print("on top of champion:", r["verdicts_on_top_of_champion_no_ci"])


if __name__ == "__main__":
    main()
