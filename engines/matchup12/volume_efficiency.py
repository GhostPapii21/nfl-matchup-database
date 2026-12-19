"""Opportunity model + efficiency model + ablation gate (Rico 2026-12-15 night).

    python -m engines.matchup12.volume_efficiency --out research/matchup12_volume_efficiency

Split every player-game's PPR into  opportunities (targets + carries)  x  PPR per opportunity, model each part from
pre-kickoff information only, and test what each part adds to the usage-only ceiling ranking.

opportunity_model (point in time: every input is known before kickoff)
  team volume   team dropbacks and designed runs, ridge on the team's and the opponent's last-7 rates, the game's
                closing spread and total (nflverse spread_line / total_line are the pre-kickoff close), the implied team
                total and pregame win probability (normal on the spread, sd 13.45)
  player share  ridge on last-7 / season target and carry share, last-3 snap share, inherited share from absent
                regulars (context.py), QB change, and script x position (RBs carry more when favoured)
  output        exp_targets, exp_carries, exp_opps = predicted team volume x predicted share
efficiency_model
  dampened rate PPR per opportunity over the last 7 games with three dampeners: yards on any one play capped at 25
                (busted coverage / one long run), touchdowns replaced by the league TD rate for that field position
                (TD luck), plays at win probability < 5% or > 95% weighted 0.3 (late-script garbage time). Tipped
                passes are not charted anywhere free, so they cannot be removed.
  matchup       opponent positional PPR allowed, def_fit (12-zone), opponent pressure rate (sack + QB hit per
                dropback, weeks before) x player deep-target share, shrunk to position with 20 opportunities
  output        exp_eff (PPR per opportunity); exp_ppr = exp_opps x exp_eff
Coverage shell / man-zone splits cannot enter: 2026 has no per-play coverage and Sharp's free tables have no weekly
history, so using them in a backtest would leak later weeks into earlier ones. They stay as report context.

Gate: the same chronological walk-forward (fit on weeks < w, score week w, w = 9..end) for
  (a) usage-only, (b) + volume, (c) + efficiency, (d) combined. Kept only if top-10 hits rise without worse RMSE.
"""
from __future__ import annotations

import argparse
import json
import os
from math import erf, sqrt

import numpy as np
import pandas as pd

from postgame_review import pbp_log

from . import audit as A, data, features as F, model as M

CAP_YDS = 25.0
GARBAGE_W = 0.3
K_EFF = 20.0
VOL = ["exp_opps", "exp_targets", "exp_carries", "team_plays_pred", "implied_tt", "wp_pre", "inherit_tgt", "inherit_car"]
EFF = ["exp_eff", "damp_eff", "def_fit", "opp_pos_ppr_rel", "opp_press_x_deep"]
BOTH = VOL + EFF + ["exp_ppr"]


def _phi(x):
    return 0.5 * (1 + erf(x / sqrt(2)))


# ------------------------------------------------------------------ team-game table
def team_games(season: int) -> pd.DataFrame:
    cols = ["game_id", "week", "season_type", "posteam", "defteam", "home_team", "pass_attempt", "sack", "qb_scramble",
            "rush_attempt", "two_point_attempt", "spread_line", "total_line", "qb_hit"]
    p = pbp_log.load_season(season, columns=cols)
    p = p[(p.season_type == "REG") & p.posteam.notna() & (p.two_point_attempt.fillna(0) == 0)]
    p["db"] = ((p.pass_attempt.fillna(0) == 1) | (p.sack.fillna(0) == 1)).astype(int)
    p["run"] = ((p.rush_attempt.fillna(0) == 1) & (p.qb_scramble.fillna(0) == 0)).astype(int)
    p["press"] = ((p.sack.fillna(0) == 1) | (p.qb_hit.fillna(0) == 1)).astype(int) * p.db
    g = p.groupby(["game_id", "week", "posteam", "defteam"]).agg(
        db=("db", "sum"), run=("run", "sum"), press=("press", "sum"), home=("home_team", "first"),
        spread=("spread_line", "first"), total=("total_line", "first")).reset_index()
    g["is_home"] = (g.posteam == g.home).astype(int)
    g["team_spread"] = np.where(g.is_home == 1, g.spread, -g.spread)   # + = this team favoured by that many
    g["implied_tt"] = g.total / 2 + g.team_spread / 2
    g["wp_pre"] = [_phi(s / 13.45) for s in g.team_spread.fillna(0)]
    return g.rename(columns={"posteam": "team", "defteam": "opp"})


def _rolling(g, week, team, col, by="team", n=7):
    x = g[(g[by] == team) & (g.week < week)].sort_values("week").tail(n)
    return float(x[col].mean()) if len(x) else np.nan


def team_features(season: int) -> pd.DataFrame:
    g = team_games(season)
    rows = []
    for _, r in g.iterrows():
        w = r.week
        rows.append({"game_id": r.game_id, "team": r.team, "week": w, "db": r.db, "run": r.run,
                     "db_l7": _rolling(g, w, r.team, "db"), "run_l7": _rolling(g, w, r.team, "run"),
                     "opp_db_allowed_l7": _rolling(g, w, r.opp, "db", by="opp"),
                     "opp_run_allowed_l7": _rolling(g, w, r.opp, "run", by="opp"),
                     "opp_press_rate": (g[(g.opp == r.opp) & (g.week < w)].press.sum() /
                                        max(g[(g.opp == r.opp) & (g.week < w)].db.sum(), 1)),
                     "team_spread": r.team_spread, "total": r.total, "implied_tt": r.implied_tt, "wp_pre": r.wp_pre})
    t = pd.DataFrame(rows)
    t["opp_press_rel"] = t.opp_press_rate / t.groupby("week").opp_press_rate.transform("mean")
    return t


# ------------------------------------------------------------------ dampened efficiency
def player_play_points(season: int) -> pd.DataFrame:
    cols = ["game_id", "week", "season_type", "posteam", "pass_attempt", "sack", "rush_attempt", "two_point_attempt",
            "receiver_player_id", "rusher_player_id", "complete_pass", "receiving_yards", "rushing_yards",
            "pass_touchdown", "rush_touchdown", "yardline_100", "wp", "qb_scramble"]
    p = pbp_log.load_season(season, columns=cols)
    p = p[(p.season_type == "REG") & (p.two_point_attempt.fillna(0) == 0)]
    rec = p[(p.pass_attempt == 1) & (p.sack.fillna(0) == 0) & p.receiver_player_id.notna()].copy()
    rec["pid"], rec["kind"] = rec.receiver_player_id, "tgt"
    rec["yds"] = np.where(rec.complete_pass == 1, rec.receiving_yards.fillna(0), 0)
    rec["td"] = rec.pass_touchdown.fillna(0)
    rec["catch"] = rec.complete_pass.fillna(0)
    ru = p[(p.rush_attempt == 1) & p.rusher_player_id.notna()].copy()
    ru["pid"], ru["kind"] = ru.rusher_player_id, "car"
    ru["yds"], ru["td"], ru["catch"] = ru.rushing_yards.fillna(0), ru.rush_touchdown.fillna(0), 0
    x = pd.concat([rec, ru], ignore_index=True)[["game_id", "week", "pid", "kind", "yds", "td", "catch",
                                                 "yardline_100", "wp"]]
    x["band"] = pd.cut(x.yardline_100, [0, 2, 5, 10, 20, 40, 100], labels=False, include_lowest=True)
    return x


def damp_eff_asof(plays: pd.DataFrame, week: int, n_games=7) -> pd.DataFrame:
    """Per player PPR per opportunity over his last n games before `week`, raw and dampened, shrunk to position."""
    h = plays[plays.week < week]
    xtd = h.groupby(["kind", "band"]).td.mean()                       # league TD rate by field position (as of)
    games = h.groupby("pid").week.apply(lambda s: set(sorted(s.unique())[-n_games:]))
    h = h[[w in games.get(p, ()) for p, w in zip(h.pid, h.week)]].copy()
    h["raw"] = h["catch"] + 0.1 * h.yds + 6 * h.td
    h["xtd"] = [xtd.get((k, b), 0.0) for k, b in zip(h.kind, h.band)]
    h["damp"] = h["catch"] + 0.1 * h.yds.clip(upper=CAP_YDS) + 6 * h.xtd
    h["w"] = np.where((h.wp < 0.05) | (h.wp > 0.95), GARBAGE_W, 1.0)
    g = h.groupby("pid").apply(lambda z: pd.Series({"n_opp": len(z), "raw_eff": z.raw.mean(),
                                                    "damp_w": float((z.damp * z.w).sum()), "w": float(z.w.sum())}),
                               include_groups=False)
    return g


# ------------------------------------------------------------------ build table
def build(season: int, weeks) -> pd.DataFrame:
    feat = pd.read_parquet(os.path.join(data.REPO, f"runs/matchup12/features_{season}.parquet"))
    feat = feat[feat.week.isin(list(weeks))].copy()
    tf = team_features(season)
    feat = feat.merge(tf[["game_id", "team", "db_l7", "run_l7", "opp_db_allowed_l7", "opp_run_allowed_l7",
                          "opp_press_rel", "team_spread", "total", "implied_tt", "wp_pre", "db", "run"]],
                      on=["game_id", "team"], how="left")
    plays = player_play_points(season)
    parts = []
    for w, g in feat.groupby("week"):
        e = damp_eff_asof(plays, w)
        g = g.join(e, on="player_id")
        parts.append(g)
    d = pd.concat(parts)
    pos_mean = d.groupby(["week", "pos"]).raw_eff.transform("mean")   # as of each week (raw_eff is as-of)
    d["damp_eff"] = (d.damp_w.fillna(0) + K_EFF * pos_mean) / (d.w.fillna(0) + K_EFF)
    d["raw_eff_s"] = (d.raw_eff.fillna(pos_mean) * d.n_opp.fillna(0) + K_EFF * pos_mean) / (d.n_opp.fillna(0) + K_EFF)
    d["opp_press_x_deep"] = d.opp_press_rel.fillna(1) * d.deep_share_l7.fillna(0)
    d["opps_game"] = d.targets_game.fillna(0) + d.carries_game.fillna(0)
    d["eff_game"] = np.where(d.opps_game > 0, d.ppr / d.opps_game.clip(lower=1), np.nan)
    d["is_rb_wp"] = d.is_rb * d.wp_pre
    return d.reset_index(drop=True)


TEAM_X = ["db_l7", "run_l7", "opp_db_allowed_l7", "opp_run_allowed_l7", "team_spread", "total"]
SHARE_TGT_X = ["tgt_share_l7", "tgt_share_szn", "snap_pct_l3", "inherit_tgt", "vac_tgt_same", "qb_change", "is_rb", "is_te"]
SHARE_CAR_X = ["carry_share_l7", "carry_share_szn", "snap_pct_l3", "inherit_car", "vac_car_same", "is_rb", "is_rb_wp"]
EFF_X = ["damp_eff", "raw_eff_s", "opp_pos_ppr_rel", "def_fit", "opp_press_x_deep", "is_rb", "is_te"]


def _ridge(tr, cols, y, ridge=1.0):
    X, mu, sd = M.matrix(tr, cols)
    return {"cols": cols, "mu": mu, "sd": sd, "b": M.fit_ridge(X, tr[y].values.astype(float), ridge)}


def _pred(m, df):
    X, _, _ = M.matrix(df, m["cols"], m["mu"], m["sd"])
    return m["b"]["b0"] + X @ np.asarray(m["b"]["w"])


def submodels(tr: pd.DataFrame, te: pd.DataFrame) -> pd.DataFrame:
    """Fit volume + efficiency on `tr` (all before the test week), predict both frames."""
    out = []
    teams = tr.drop_duplicates(["game_id", "team"])
    m_db, m_run = _ridge(teams, TEAM_X, "db"), _ridge(teams, TEAM_X, "run")
    tr = tr.assign(tgt_sh_game=tr.targets_game.fillna(0) / tr.db.clip(lower=1),
                   car_sh_game=tr.carries_game.fillna(0) / tr.run.clip(lower=1))
    m_ts, m_cs = _ridge(tr, SHARE_TGT_X, "tgt_sh_game"), _ridge(tr, SHARE_CAR_X, "car_sh_game")
    tre = tr[tr.opps_game >= 3]
    m_eff = _ridge(tre, EFF_X, "eff_game")
    for df in (tr, te):
        df = df.copy()
        db, run = np.clip(_pred(m_db, df), 20, 60), np.clip(_pred(m_run, df), 10, 45)
        df["team_plays_pred"] = db + run
        df["exp_targets"] = db * np.clip(_pred(m_ts, df), 0, 0.5)
        df["exp_carries"] = run * np.clip(_pred(m_cs, df), 0, 0.9)
        df["exp_opps"] = df.exp_targets + df.exp_carries
        df["exp_eff"] = np.clip(_pred(m_eff, df), 0.2, 3.0)
        df["exp_ppr"] = df.exp_opps * df.exp_eff
        out.append(df)
    return out[0], out[1]


OUT_COLS = ["team_plays_pred", "exp_targets", "exp_carries", "exp_opps", "exp_eff", "exp_ppr"]


def asof_table(d: pd.DataFrame) -> pd.DataFrame:
    """Each row gets volume / efficiency predictions from submodels fit only on weeks before its own week, so the
    breakout model never trains on a submodel that saw the row. The first week (nothing earlier) uses the naive
    rolling values: opportunities = last-7 per game, efficiency = shrunk raw rate."""
    parts = []
    for w in sorted(d.week.unique()):
        tr, te = d[d.week < w], d[d.week == w]
        if len(tr) < 250:
            te = te.copy()
            te["exp_targets"], te["exp_carries"] = te.tgt_pg_l7.fillna(0), te.car_pg_l7.fillna(0)
            te["team_plays_pred"] = te.db_l7 + te.run_l7
            te["exp_opps"] = te.exp_targets + te.exp_carries
            te["exp_eff"] = te.raw_eff_s
            te["exp_ppr"] = te.exp_opps * te.exp_eff
        else:
            _, te = submodels(tr, te)
        parts.append(te)
    return pd.concat(parts)


def walkforward(d: pd.DataFrame, weeks, feats, k=10):
    rows, preds = [], []
    for w in weeks:
        tr, te = d[d.week < w], d[d.week == w]
        if te.empty:
            continue
        p = M.predict(M.fit(tr, feats), te)
        rows.append({"week": w, **M.score_week(te, p, k)})
        preds.append(te.join(p))
    return pd.DataFrame(rows), pd.concat(preds)


def decomposition(d: pd.DataFrame, weeks):
    """Volume error vs efficiency error, every week (fit on earlier weeks), against naive rolling baselines."""
    rows = []
    for w in weeks:
        tr, te = d[d.week < w], d[d.week == w]
        if len(tr) < 300 or te.empty:
            continue
        naive_opp = te.tgt_pg_l7.fillna(0) + te.car_pg_l7.fillna(0)
        e = te[te.opps_game >= 3]
        rows.append({"week": w, "n": len(te), "opp_mae_model": float((te.exp_opps - te.opps_game).abs().mean()),
                     "opp_mae_rolling": float((naive_opp - te.opps_game).abs().mean()),
                     "eff_mae_model": float((e.exp_eff - e.eff_game).abs().mean()),
                     "eff_mae_rolling_raw": float((e.raw_eff_s - e.eff_game).abs().mean()),
                     "ppr_mae_model": float((te.exp_ppr - te.ppr).abs().mean()),
                     "ppr_mae_rolling": float((te.ppr_l7 - te.ppr).abs().mean()),
                     "n_eff": len(e)})
    return pd.DataFrame(rows)


def run(out):
    os.makedirs(out, exist_ok=True)
    res = {"milestones": {"baseline_2026": "22/60", "first_milestone": 0.45, "target": 0.62}}
    for season, end in ((2025, 18), (2026, 14)):
        d = asof_table(build(season, range(3, end + 1)))
        d[["season", "week", "game_id", "team", "player_id"] + OUT_COLS + ["damp_eff", "raw_eff_s", "opp_press_x_deep",
           "implied_tt", "wp_pre", "team_spread", "total"]].to_parquet(
            os.path.join(data.REPO, f"runs/matchup12/volume_efficiency_{season}.parquet"))
        dec = decomposition(d, range(5, end + 1))
        steps = {"a_usage_only": F.BASE, "b_plus_volume": F.BASE + VOL, "c_plus_efficiency": F.BASE + EFF,
                 "d_combined": F.BASE + BOTH}
        wk = list(range(9, end + 1))
        sc, base_w = {}, None
        for name, fs in steps.items():
            w, pr = walkforward(d, wk, fs)
            if base_w is None:
                base_w = w
            m = base_w.merge(w, on="week", suffixes=("_a", ""))
            dh = (m.hits - m.hits_a).values
            sc[name] = {"hits": int(w.hits.sum()), "calls": int(10 * len(w)), "hit_rate": round(float(w.hits.sum() / (10 * len(w))), 3),
                        "hits_vs_usage": int(dh.sum()), "hits_vs_usage_ci95": A.boot_ci(dh),
                        "rmse": round(float(w.rmse.mean()), 4), "q90_loss": round(float(w.q90_loss.mean()), 4),
                        "logloss": round(float(w.logloss.mean()), 5), "weekly_hits": w.hits.tolist()}
            if name == "d_combined":
                pr.sort_values(["week", "p_breakout"], ascending=[True, False]).groupby("week").head(10)[
                    ["week", "name", "pos", "team", "opp", "p_breakout", "exp_opps", "exp_eff", "exp_ppr", "ppr", "breakout"]
                ].to_csv(os.path.join(out, f"top10_combined_{season}.csv"), index=False)
        # rank by exp_ppr alone (no breakout model) as a sanity line
        alone = []
        for w in wk:
            te = d[d.week == w]
            alone.append(int(te.sort_values("exp_ppr", ascending=False).head(10).breakout.sum()))
        a_rmse = sc["a_usage_only"]["rmse"]
        keep = {n: (s["hits"] > sc["a_usage_only"]["hits"] and s["rmse"] <= a_rmse) for n, s in sc.items() if n != "a_usage_only"}
        res[season] = {"weeks": [wk[0], wk[-1]], "ablation": sc, "exp_ppr_rank_only_hits": int(sum(alone)),
                       "gate_keep": keep, "decomposition_mean": dec.drop(columns="week").mean().round(3).to_dict(),
                       "decomposition_weeks": dec.round(3).to_dict("records")}
    json.dump(res, open(os.path.join(out, "walkforward.json"), "w"), indent=1, default=float)
    return res


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=os.path.join(data.REPO, "research/matchup12_volume_efficiency"))
    r = run(ap.parse_args(argv).out)
    for s in (2025, 2026):
        v = r[s]
        print(f"== {s} weeks {v['weeks']}")
        for n, x in v["ablation"].items():
            print(f"  {n:18s} {x['hits']}/{x['calls']} ({x['hit_rate']:.1%}) d={x['hits_vs_usage']:+d} CI {x['hits_vs_usage_ci95']} rmse {x['rmse']} q90 {x['q90_loss']} ll {x['logloss']}")
        print("  exp_ppr rank only:", v["exp_ppr_rank_only_hits"], " gate keep:", v["gate_keep"])
        print("  decomposition:", v["decomposition_mean"])


if __name__ == "__main__":
    main()


# ------------------------------------------------------------------ hooks for the loop and the live report
MERGE_COLS = OUT_COLS + ["damp_eff", "raw_eff_s", "opp_press_x_deep", "implied_tt", "wp_pre", "team_spread", "total"]


def cache_path(season):
    return os.path.join(data.REPO, f"runs/matchup12/volume_efficiency_{season}.parquet")


def refresh_cache(season: int, end_week: int) -> pd.DataFrame:
    d = asof_table(build(season, range(3, end_week + 1)))
    out = d[["season", "week", "game_id", "team", "player_id"] + MERGE_COLS]
    out.to_parquet(cache_path(season))
    return out


def attach(df: pd.DataFrame, season: int) -> pd.DataFrame:
    """Join the as-of volume / efficiency columns onto loop feature rows (refreshing the cache if weeks are missing)."""
    need = set(df.week.unique())
    c = pd.read_parquet(cache_path(season)) if os.path.exists(cache_path(season)) else None
    if c is None or not need <= set(c.week.unique()):
        c = refresh_cache(season, int(max(need)))
    df = df.drop(columns=[x for x in MERGE_COLS if x in df.columns])
    return df.merge(c[["game_id", "player_id"] + MERGE_COLS], on=["game_id", "player_id"], how="left")


def live_lines(week: int, season: int = 2026) -> dict:
    """{game_id: (home spread_line in nflverse sign = home favoured by, total)} from pregame/direct_lines (FanDuel)."""
    import glob
    out = {}
    for f in glob.glob(os.path.join(data.REPO, f"pregame/direct_lines/{season}_{week:02d}_*.json")):
        d = json.load(open(f))
        gid = d["game_id"]
        home = gid.split("_")[-1]
        from pregame.coverage_rates import NAME2AB
        sp = [r for r in d["rows"] if r.get("book") == "fanduel" and r.get("market") == "spread"]
        tot = [r for r in d["rows"] if r.get("book") == "fanduel" and r.get("market") == "total"]
        hs = [r["line"] for r in sp if NAME2AB.get(r["side"]) == home]
        out[gid] = (-hs[0] if hs else np.nan, tot[0]["line"] if tot else np.nan)
    return out


def live(df: pd.DataFrame, season: int, week: int) -> pd.DataFrame:
    """Volume / efficiency columns for live (pre-game) rows of `week`, submodels fit on every earlier week."""
    hist = build(season, range(3, week))
    g = team_games(season)
    lines = live_lines(week, season)
    rows = []
    for _, r in df[["game_id", "team", "opp"]].drop_duplicates().iterrows():
        home = r.game_id.split("_")[-1]
        sl, tot = lines.get(r.game_id, (np.nan, np.nan))
        ts = sl if r.team == home else -sl
        rows.append({"game_id": r.game_id, "team": r.team, "db_l7": _rolling(g, week, r.team, "db"),
                     "run_l7": _rolling(g, week, r.team, "run"),
                     "opp_db_allowed_l7": _rolling(g, week, r.opp, "db", by="opp"),
                     "opp_run_allowed_l7": _rolling(g, week, r.opp, "run", by="opp"),
                     "opp_press_rate": g[(g.opp == r.opp) & (g.week < week)].press.sum() / max(g[(g.opp == r.opp) & (g.week < week)].db.sum(), 1),
                     "team_spread": ts, "total": tot, "implied_tt": tot / 2 + ts / 2 if np.isfinite(ts) and np.isfinite(tot) else np.nan,
                     "wp_pre": _phi(ts / 13.45) if np.isfinite(ts) else 0.5})
    t = pd.DataFrame(rows)
    t["opp_press_rel"] = t.opp_press_rate / t.opp_press_rate.mean()
    x = df.drop(columns=[c for c in t.columns if c in df.columns and c not in ("game_id", "team")]).merge(t, on=["game_id", "team"], how="left")
    e = damp_eff_asof(player_play_points(season), week)
    x = x.join(e, on="player_id")
    pm = x.groupby("pos").raw_eff.transform("mean")
    x["damp_eff"] = (x.damp_w.fillna(0) + K_EFF * pm) / (x.w.fillna(0) + K_EFF)
    x["raw_eff_s"] = (x.raw_eff.fillna(pm) * x.n_opp.fillna(0) + K_EFF * pm) / (x.n_opp.fillna(0) + K_EFF)
    x["opp_press_x_deep"] = x.opp_press_rel.fillna(1) * x.deep_share_l7.fillna(0)
    x["is_rb_wp"] = x.is_rb * x.wp_pre
    for c in ("implied_tt",):
        x[c] = x[c].fillna(hist[c].mean())
    _, x = submodels(hist, x)
    x["lines_source"] = "FanDuel direct lines" if lines else "none (neutral)"
    return x
