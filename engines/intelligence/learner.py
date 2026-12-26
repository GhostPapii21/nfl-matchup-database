"""The learned player forecast: what he will do, with a full range, and the chance he beats a line.

Two learners (boosted trees and a ridge regression) are averaged. They see only what was known before kickoff: his recent
usage, who else is in or out, the expected game script, the defense, and the book's line. The range comes from how far
earlier forecasts of the same size missed. Finished and coming games go through the same code (`frame`), so a number is
built the same way in the test and on game day.

Known simplification: in the test, who played and which quarterback threw first are taken as known. That is true about
90 minutes before kickoff, not on Tuesday.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

from engines.intelligence import history as H, line_results as L

VERSION = "learner/1"
STAT = ["targets", "receptions", "rec_yds", "carries", "rush_yds", "rush_rec_yds", "pass_att", "pass_yds"]
FLOOR = {"targets": 2.5, "receptions": 1.7, "rec_yds": 15, "carries": 4, "rush_yds": 15, "rush_rec_yds": 25, "pass_att": 15, "pass_yds": 100}   # smaller roles are not forecast
SCALE = {"targets": 1.3, "receptions": 1.0, "rec_yds": 14.0, "carries": 2.5, "rush_yds": 14.0, "rush_rec_yds": 17.0, "pass_att": 5.0, "pass_yds": 45.0}
U = np.arange(1, 100) / 100
QC = [f"q{i:02d}" for i in range(1, 100)]
KEY = ["game_id", "player_id", "market"]
OUTCOMES = [*STAT, "ay", "rz"]
# One group of information each. A challenger can add or drop any of them.
GROUPS = {
    "usage": ["ts_e8", "cs_e8", "targets_e8", "carries_e8", "rec_yds_e8", "rush_yds_e8", "receptions_e8", "pass_att_e8", "pass_yds_e8", "ypt", "ypc", "games", "gap", "same_team", "posn", "week"],
    "recent": [f"{c}_{k}" for c in ("ts", "cs", "targets", "carries", "rec_yds", "rush_yds", "receptions", "pass_att", "pass_yds") for k in ("1", "e2")] + ["ts_trend", "cs_trend"],
    "snaps": ["snap_1", "snap_e2", "snap_e8", "snap_trend"],
    "teammates": [f"{a}_{c}" for a in ("sum", "same", "rank") for c in ("ts_e8", "cs_e8", "snap_e2")],
    "script": ["pts", "spread", "total"],
    "team": ["o_att", "o_car", "o_proe", "o_plays", "home", "indoor"],
    "defense": ["d_att", "d_car", "d_proe", "d_plays", "dv_rec_yds", "dv_rush_yds", "dv_targets"],
    "qb": ["qb_ypa", "new_qb"],
    "book": [f"{a}_{m}" for a in ("L", "O") for m in L.MARKETS.values()],
    "air": ["ays_e2", "ays_e8"],
    "redzone": ["rz_e2", "rz_e8"],
    "alike": ["alike_lean"],                            # pass rate over expected in the 40 most alike earlier games (situations.py)
}
DEFAULT = {"groups": ["usage", "recent", "snaps", "teammates", "script", "team", "defense", "qb", "book"], "trees": 90, "leaves": 8, "ridge": 300, "near": 500, "blend": 0.5, "since": 2023, "lean": {}, "far": {}, "apart": []}


def logit(p):
    p = np.clip(np.asarray(p, float), .01, .99)
    return np.log(p / (1 - p))


def sigmoid(x):
    return 1 / (1 + np.exp(-np.asarray(x, float)))


# -- inputs -----------------------------------------------------------------------------------------------------------

def snaps(root=H.ROOT):
    """Every offensive player with a snap, 2024 on, by GSIS id."""
    base = Path(root) / H.NFLVERSE
    pins = json.loads((Path(root) / "engines/current_inputs.json").read_text())["inputs"]
    ids = pd.concat([pd.read_parquet(f, columns=["pfr_id", "gsis_id"]) for f in (base / "ros_2025.parquet", Path(root) / pins["roster_2026"]["path"])]).dropna().drop_duplicates("pfr_id")
    d = pd.concat([pd.read_parquet(f) for f in (base / "snap_counts_2024.parquet", base / "snaps_2025.parquet", Path(root) / pins["snaps_2026"]["path"])], ignore_index=True)
    d = d[(d.offense_snaps > 0) & d.position.isin(["QB", "RB", "FB", "HB", "WR", "TE"])].copy()
    d["player_id"] = d.pfr_player_id.map(dict(zip(ids.pfr_id, ids.gsis_id)))
    n = pd.read_parquet(base / "stats_player_week_2024.parquet", columns=["team", "player_id", "player_display_name"]).drop_duplicates()
    names = {(t, L._norm(p)): i for t, i, p in n.itertuples(index=False)}
    k = d.player_id.isna()
    d.loc[k, "player_id"] = [names.get((t, L._norm(p))) for t, p in zip(d[k].team, d[k].player)]
    return d.dropna(subset=["player_id"])[["game_id", "season", "week", "team", "player_id", "offense_pct"]].drop_duplicates(["game_id", "player_id"])


def _ewm(s, by, half):
    """Recent average that never sees its own row."""
    return s.groupby(by, sort=False).shift(1).groupby(by, sort=False).transform(lambda v: v.ewm(halflife=half, ignore_na=True).mean())


def frame(hist, snap, lines, coming=None):
    """One row per player, game and market. `coming` = {"teams": rows like hist.teams, "players": game_id/team/player_id, "qbs": {(game, team): id}}."""
    d, t = hist.plays, hist.teams
    a = (d.pass_attempt == 1) & (d.sack != 1) & d.receiver_player_id.notna()
    air = d[a].assign(ay=d.air_yards.clip(lower=0).fillna(0), rz=(d.yardline_100 <= 20) * 1.0).groupby(["game_id", "receiver_player_id"])[["ay", "rz"]].sum().rename_axis(["game_id", "player_id"]).reset_index()
    p = hist.players
    have = pd.MultiIndex.from_frame(snap[["game_id", "player_id"]])
    cols = ["game_id", "season", "week", "team", "player_id"]
    parts = [snap[[*cols, "offense_pct"]], p.loc[~pd.MultiIndex.from_frame(p[["game_id", "player_id"]]).isin(have), cols]]
    if coming is not None:
        c = coming["teams"]
        t = pd.concat([t[~t.game_id.isin(c.game_id)], c], ignore_index=True)
        parts = [x[~x.game_id.isin(c.game_id)] for x in parts] + [coming["players"].merge(c[["game_id", "team", "season", "week"]], on=["game_id", "team"])[cols]]
    g = pd.concat(parts, ignore_index=True)
    g = g.merge(p[["game_id", "player_id", *STAT]], on=["game_id", "player_id"], how="left").merge(air, on=["game_id", "player_id"], how="left")
    g[OUTCOMES] = g[OUTCOMES].fillna(0.0)
    g["pos"] = g.player_id.map(hist.pos)
    g = g.merge(t[["game_id", "team", "opp", "tgt", "car", "spread", "total", "home", "indoor"]], on=["game_id", "team"])
    g["k"] = g.season * 100 + g.week
    g = g.sort_values(["k", "game_id", "player_id"]).reset_index(drop=True)
    g["ts"], g["cs"], g["snap"] = g.targets / g.tgt.clip(lower=1), g.carries / g.car.clip(lower=1), g.offense_pct
    g["ays"] = g.ay / g.groupby(["game_id", "team"]).ay.transform("sum").clip(lower=1)
    by, f = g.player_id, {}
    for c in ("ts", "cs", "snap", "targets", "carries", "rec_yds", "rush_yds", "receptions", "pass_att", "pass_yds", "ays", "rz", "rush_rec_yds"):
        f[f"{c}_1"], f[f"{c}_e2"], f[f"{c}_e8"] = g[c].groupby(by, sort=False).shift(1), _ewm(g[c], by, 2), _ewm(g[c], by, 8)
    f = pd.DataFrame(f)
    f["snap_trend"], f["ts_trend"], f["cs_trend"] = f.snap_1 - f.snap_e8, f.ts_e2 - f.ts_e8, f.cs_e2 - f.cs_e8
    f["ypt"], f["ypc"] = f.rec_yds_e8 / f.targets_e8.clip(lower=.5), f.rush_yds_e8 / f.carries_e8.clip(lower=.5)
    f["games"], f["gap"] = by.groupby(by, sort=False).cumcount(), g.k - g.k.groupby(by, sort=False).shift(1)
    f["same_team"] = (g.team.groupby(by, sort=False).shift(1) == g.team) * 1.0
    g = pd.concat([g, f], axis=1)
    x = t.sort_values(["season", "week", "game_id", "team"]).reset_index(drop=True)
    for c in ("att", "car", "proe", "plays"):
        x[f"o_{c}"], x[f"d_{c}"] = _ewm(x[c], x.team, 5), _ewm(x[c], x.opp, 5)
    g = g.merge(x[["game_id", "team", *[c for c in x if c[:2] in ("o_", "d_")]]], on=["game_id", "team"], how="left")
    g["pts"], g["home"], g["indoor"] = (g.total + g.spread) / 2, g.home * 1.0, g.indoor * 1.0
    for c in ("ts_e8", "cs_e8", "snap_e2"):
        g[f"sum_{c}"] = g.groupby(["game_id", "team"])[c].transform("sum")
        k = g.groupby(["game_id", "team", "pos"])[c]
        g[f"same_{c}"], g[f"rank_{c}"] = k.transform("sum") - g[c].fillna(0), k.rank(ascending=False)
    w = d[(d.pass_attempt == 1) & (d.passer_player_id.map(hist.pos) == "QB")].sort_values("game_seconds_remaining", ascending=False, kind="stable").drop_duplicates(["game_id", "posteam"])
    first = set(zip(w.game_id, w.posteam, w.passer_player_id))              # the starter. Who threw most is only known after the game
    q = g[[t in first for t in zip(g.game_id, g.team, g.player_id)]]
    if coming is not None and coming.get("qbs"):
        want = pd.Series(list(zip(g.game_id, g.team, g.player_id))).isin([(a, b, i) for (a, b), i in coming["qbs"].items()])
        q = pd.concat([q, g[want.to_numpy()]])
    q = q.assign(qb=q.player_id, qb_ypa=q.pass_yds_e8 / q.pass_att_e8.clip(lower=5)).sort_values("k")
    q["new_qb"] = (q.qb != q.groupby("team").qb.shift(1)) * 1.0
    g = g.merge(q[["game_id", "team", "qb", "qb_ypa", "new_qb"]], on=["game_id", "team"], how="left")
    for m, per in (("rec_yds", "targets"), ("rush_yds", "carries"), ("targets", None)):
        z = g.groupby(["k", "game_id", "opp", "pos"])[[m, *([per] if per else [])]].sum().reset_index().sort_values(["k", "game_id"])
        key = z.opp + z.pos
        z[f"dv_{m}"] = _ewm(z[m], key, 8) / (_ewm(z[per], key, 8).clip(lower=.5) if per else 1)
        g = g.merge(z[["game_id", "opp", "pos", f"dv_{m}"]], on=["game_id", "opp", "pos"], how="left")
    from engines.intelligence import situations as S
    g = g.merge(S.recall(hist, coming), on=["game_id", "team"], how="left")
    g["posn"] = g.pos.map({"QB": 0, "RB": 1, "WR": 2, "TE": 3})
    ln = lines.assign(lo=logit(lines.fair_over).clip(-3, 3))
    for a, v in (("L_", "line"), ("O_", "lo")):
        w = ln.pivot_table(index=["game_id", "player_id"], columns="market", values=v).reindex(columns=list(L.MARKETS.values())).add_prefix(a).reset_index()
        g = g.merge(w, on=["game_id", "player_id"], how="left")
    rows = []
    for m in STAT:
        r = g[(g[f"{m}_e8"] >= FLOOR[m]) & (g.pos.notna()) & ((g.player_id == g.qb) if m[:4] == "pass" else (g.pos != "QB") | (m in ("carries", "rush_yds")))]
        rows.append(r.assign(market=m, actual=r[m], usual=r[f"{m}_e8"]))
    return pd.concat(rows, ignore_index=True)


# -- learning ---------------------------------------------------------------------------------------------------------

def features(cfg):
    return [c for g in cfg["groups"] for c in GROUPS[g]]


def _trees(cfg, a, y, b):
    from sklearn.ensemble import HistGradientBoostingRegressor as Trees
    return Trees(max_iter=cfg["trees"], learning_rate=.05, max_leaf_nodes=cfg["leaves"], min_samples_leaf=40, l2_regularization=20, max_features=.35, random_state=1, early_stopping=False).fit(a, y).predict(b)


def _ridge(cfg, a, y, b):
    m = np.array([np.median(c[~np.isnan(c)]) if (~np.isnan(c)).any() else 0.0 for c in a.T])
    a, b = np.where(np.isnan(a), m, a), np.where(np.isnan(b), m, b)
    mu, s = a.mean(0), a.std(0) + 1e-9
    a, b = np.clip((a - mu) / s, -4, 4), np.clip((b - mu) / s, -4, 4)
    return b @ np.linalg.solve(a.T @ a + cfg["ridge"] * np.eye(a.shape[1]), a.T @ (y - y.mean())) + y.mean()


def _point(cfg, tr, te):
    f = features(cfg)
    a, b, y, w = tr[f].to_numpy(float), te[f].to_numpy(float), tr.actual.to_numpy(float), cfg["blend"]
    p = (w * _trees(cfg, a, y, b) if w else 0) + ((1 - w) * _ridge(cfg, a, y, b) if w < 1 else 0)
    return np.maximum(p, .15 * te.usual.to_numpy(float))


def forecast(cfg, tr, te):
    """99 quantiles for each row of `te` (one market), learned on `tr` only. Misses are measured on games left out of the fit."""
    fold = tr.game_id.factorize()[0] % 4
    out = np.zeros(len(tr))
    for i in range(4):
        out[fold == i] = _point(cfg, tr[fold != i], tr[fold == i])
    m, miss, size, k = _point(cfg, tr, te), tr.actual.to_numpy(float) / out, np.log(out), min(cfg["near"], len(tr) // 3)
    q = np.array([np.quantile(miss[near(size - np.log(v), k, same)], U) * v for v, same in zip(m, alike(cfg, tr, te))])
    q = lean(q, te, cfg)
    return te[[*KEY, "season", "week", "k", "team", "actual"]].assign(point=m, **{c: q[:, i] for i, c in enumerate(QC)})


def alike(cfg, tr, te):
    """For each row of `te`, which earlier misses may shape its range: all of them, or only quarterbacks' (or everyone else's) in an "apart" market."""
    if te.market.iloc[0] not in cfg.get("apart", ()):
        return [None] * len(te)
    a = (tr.pos == "QB").to_numpy()
    return [a if p == "QB" else ~a for p in te.pos]


def near(gap, k, same=None):
    """The k earlier forecasts closest in size. A small group is used whole rather than filled up from the other one."""
    gap = np.abs(gap)
    if same is None or same.sum() < 100:
        return np.argpartition(gap, k)[:k]
    i = np.flatnonzero(same)
    return i if len(i) <= k else i[np.argpartition(gap[i], k)[:k]]


def lean(q, te, cfg):
    """Move a market's whole range part way to the book's line, keeping its shape. No line, no move."""
    w, far = te.market.map(cfg.get("lean") or {}).fillna(0).to_numpy(float), te.market.map(cfg.get("far") or {}).fillna(0).to_numpy(float)
    if not w.any() and not far.any():
        return q
    line = np.array([r.get(f"L_{r['market']}", np.nan) for r in te.to_dict("records")], float)
    mid = q[:, 49]
    w = np.where((far > 0) & (np.nan_to_num(line) >= 1.2 * mid), np.maximum(w, far), w)          # "far": only where the line is 1.2 times ours or more
    return q * np.where(np.isfinite(line) & (w > 0), ((1 - w) * mid + w * np.nan_to_num(line)) / np.maximum(mid, .5), 1.0)[:, None]


def walk(x, cfg, blocks):
    """Forecast each block of weeks from earlier weeks only."""
    out = []
    for m in STAT:
        z = x[x.market == m]
        for ks in blocks:
            tr, te = z[(z.k < min(ks)) & (z.k >= cfg["since"] * 100)], z[z.k.isin(ks)]
            if len(te) and len(tr) >= 300:
                out.append(forecast(cfg, tr, te))
    return pd.concat(out, ignore_index=True)


def blocks(x, first=202505, size=3):
    ks = sorted(k for k in x.k.unique() if k >= first and k % 100 <= 18)
    return [b for s in sorted({k // 100 for k in ks}) for w in [[k for k in ks if k // 100 == s]] for b in (w[i:i + size] for i in range(0, len(w), size))]


# -- chances ----------------------------------------------------------------------------------------------------------

def p_over(q, line):
    q = np.asarray(q, float)
    return float((q > line).mean() + .5 * (q == line).mean())


def fit_chance(d):
    """How far to trust our chance against the book's no-vig chance, learned on finished forecasts. Starts from the book."""
    a = np.c_[np.ones(len(d)), logit(d.fair_over), logit(d.p_raw) - logit(d.fair_over)]
    y, start = (d.result == "OVER").to_numpy(float), np.array([0.0, 1.0, 0.0])
    w = start.copy()
    for _ in range(30):
        p = sigmoid(a @ w)
        w = w + np.linalg.solve((a * (p * (1 - p))[:, None]).T @ a + 20 * np.eye(3), a.T @ (y - p) - 20 * (w - start))
    return w


def chance(w, fair, raw):
    return sigmoid(w[0] + w[1] * logit(fair) + w[2] * (logit(raw) - logit(fair)))
