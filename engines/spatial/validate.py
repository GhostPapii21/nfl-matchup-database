"""Chronological walk-forward validation + ablation ladder for the spatial engine.

For each test week W, every input is fitted from plays with game_date < first kickoff of W (Context(cutoff)).
Active sets come from that game's snap counts (players with >=1 offensive snap; pregame-knowable up to in-game
DNPs) — the same set is used by every variant, so variant comparisons are paired.

    python -m engines.spatial.validate prefit-role  --out engines/spatial/role_fit.json
    python -m engines.spatial.validate run --weeks 2025:10-18 2026:4-12 --n 4000 --out runs/spatial_wf/rows.parquet
    python -m engines.spatial.validate report --rows runs/spatial_wf/rows.parquet --out runs/spatial_wf/report.json
"""
from __future__ import annotations

import argparse
import json
import os
import time

import numpy as np
import pandas as pd

from . import data as D
from .build import Context, VARIANTS, team_spec
from .fit import POS_GROUP, allocation, AllocParams, role_concentration
from .sim import simulate_game

THR = {"targets": [4.5, 6.5, 8.5], "rec": [2.5, 4.5, 6.5], "rec_yds": [29.5, 49.5, 69.5, 89.5],
       "carries": [9.5, 14.5, 19.5], "rush_yds": [39.5, 59.5, 79.5]}
SKILL = {"WR", "TE", "RB", "FB"}


def crps(samples, y):
    x = np.sort(np.asarray(samples, float))
    n = len(x)
    a = np.abs(x - y).mean()
    b = (2 * np.arange(1, n + 1) - n - 1) @ x / (n * n)
    return float(a - b)


def week_games(season, week):
    g = D.games()
    return g[(g.season == season) & (g.week == week)]


def actives_for(game_id, team, T, R, snaps, pos):
    s = snaps[(snaps.game_id == game_id) & (snaps.team == team) & (snaps.offense_snaps > 0)]
    ids = set(s.loc[s.position.isin(list(SKILL)), "gsis_id"].dropna())
    gt = T[(T.game_id == game_id) & (T.posteam == team)]
    gr = R[(R.game_id == game_id) & (R.posteam == team)]
    unmapped_fallback = set(gt.receiver_player_id) - ids if s.gsis_id.isna().any() or len(ids) == 0 else set()
    rec = sorted(ids | unmapped_fallback)
    qb = gt.passer_player_id.value_counts().index[0] if len(gt) else None
    rush = sorted({p for p in rec if POS_GROUP.get(pos.get(p, "WR")) == "RB"} | ({qb} if qb else set()))
    if not rush and len(gr):
        rush = sorted(set(gr.rusher_player_id))
    return qb, rec, rush


def actual_lines(game_id, T, R):
    t = T[T.game_id == game_id]
    r = R[R.game_id == game_id]
    a = t.groupby("receiver_player_id").agg(targets=("cmp", "size"), rec=("cmp", "sum"), rec_yds=("yds", "sum"))
    b = r.groupby("rusher_player_id").agg(carries=("yds", "size"), rush_yds=("yds", "sum"))
    return a, b


def run(weeks, n, out, variants=None, seed=20261130):
    variants = variants or list(VARIANTS)
    T = D.targets()
    R = D.rushes()
    snaps = D.snaps()
    pos = D.positions()
    rows = []
    manifest = []
    for season, week in weeks:
        g = week_games(season, week)
        if g.empty:
            continue
        cutoff = g.game_date.min()
        t0 = time.time()
        ctx = Context(cutoff)
        for gm in g.itertuples(index=False):
            spread = T.loc[T.game_id == gm.game_id, "spread_line"]
            mu = float(spread.iloc[0]) if len(spread) and np.isfinite(spread.iloc[0]) else 1.5
            act = {}
            for tm in (gm.home, gm.away):
                act[tm] = actives_for(gm.game_id, tm, T, R, snaps, pos)
            if any(a[0] is None for a in act.values()):
                continue
            atr, aru = actual_lines(gm.game_id, T, R)
            for vn in variants:
                v = VARIANTS[vn]
                specs = {tm: team_spec(ctx, tm, (gm.away if tm == gm.home else gm.home), *act[tm], v) for tm in act}
                res = simulate_game(specs[gm.home], specs[gm.away], mu, ctx.vol.margin_sd, n, seed + hash(gm.game_id) % 10_000)
                for tm in act:
                    sp, o = specs[tm], res[tm]
                    for i, pid in enumerate(sp.players[:-1]):
                        rec = dict(variant=vn, season=season, week=week, game_id=gm.game_id, team=tm, player_id=pid,
                                   pos=sp.pos[i], kind="recv")
                        for m in ("targets", "rec", "rec_yds"):
                            x = o[m][:, i]
                            y = float(atr[m].get(pid, 0.0)) if pid in atr.index else 0.0
                            rec.update({f"{m}_y": y, f"{m}_mean": float(x.mean()), f"{m}_p50": float(np.median(x)),
                                        f"{m}_p10": float(np.quantile(x, .1)), f"{m}_p90": float(np.quantile(x, .9)),
                                        f"{m}_crps": crps(x, y)})
                            for th in THR[m]:
                                rec[f"{m}_pover_{th}"] = float((x > th).mean())
                        rows.append(rec)
                    if vn == variants[0]:
                        for j, pid in enumerate(sp.rushers[:-1]):
                            rec = dict(variant="rush", season=season, week=week, game_id=gm.game_id, team=tm,
                                       player_id=pid, pos=sp.rpos[j], kind="rush")
                            for m in ("carries", "rush_yds"):
                                x = o[m][:, j]
                                y = float(aru[m].get(pid, 0.0)) if pid in aru.index else 0.0
                                rec.update({f"{m}_y": y, f"{m}_mean": float(x.mean()), f"{m}_p50": float(np.median(x)),
                                            f"{m}_p10": float(np.quantile(x, .1)), f"{m}_p90": float(np.quantile(x, .9)),
                                            f"{m}_crps": crps(x, y)})
                                for th in THR[m]:
                                    rec[f"{m}_pover_{th}"] = float((x > th).mean())
                            rows.append(rec)
        manifest.append(dict(season=season, week=week, cutoff=cutoff, games=int(len(g)), seconds=round(time.time() - t0, 1)))
        print(manifest[-1], flush=True)
        pd.DataFrame(rows).to_parquet(out)
    json.dump({"weeks": manifest, "n_trials_per_game_variant": n, "variants": variants,
               "provenance": D.provenance()}, open(out.replace(".parquet", ".manifest.json"), "w"), indent=1)


def _metrics(d, m):
    y = d[f"{m}_y"].values
    out = {"n": int(len(d)), "mae_median": float(np.abs(d[f"{m}_p50"] - y).mean()),
           "rmse_mean": float(np.sqrt(((d[f"{m}_mean"] - y) ** 2).mean())),
           "bias_mean": float((d[f"{m}_mean"] - y).mean()), "crps": float(d[f"{m}_crps"].mean()),
           "cov80": float(((y >= d[f"{m}_p10"]) & (y <= d[f"{m}_p90"])).mean())}
    br = []
    for th in THR[m]:
        p = d[f"{m}_pover_{th}"].clip(1e-4, 1 - 1e-4)
        o = (y > th).astype(float)
        br.append(float(((p - o) ** 2).mean()))
        out[f"brier_{th}"] = br[-1]
        out[f"logloss_{th}"] = float(-(o * np.log(p) + (1 - o) * np.log(1 - p)).mean())
        out[f"pred_{th}"] = float(p.mean())
        out[f"obs_{th}"] = float(o.mean())
    return out


def report(rows_path, out):
    r = pd.read_parquet(rows_path)
    rep = {"overall": {}, "by_position": {}, "by_season": {}, "paired_vs_V0": {}}
    rv = r[r.kind == "recv"]
    for v, d in rv.groupby("variant"):
        rep["overall"][v] = {m: _metrics(d, m) for m in ("targets", "rec", "rec_yds")}
        rep["by_position"][v] = {p: {m: _metrics(x, m) for m in ("targets", "rec_yds")} for p, x in d.groupby("pos")}
        rep["by_season"][v] = {int(s): {m: _metrics(x, m) for m in ("targets", "rec_yds")} for s, x in d.groupby("season")}
    # paired bootstrap of CRPS differences vs V0 (resampling games)
    base = rv[rv.variant == "V0_baseline_no_zones"].set_index(["game_id", "player_id"])
    rng = np.random.default_rng(3)
    for v, d in rv.groupby("variant"):
        if v == "V0_baseline_no_zones":
            continue
        j = d.set_index(["game_id", "player_id"]).join(base, rsuffix="_b", how="inner")
        res = {}
        for m in ("targets", "rec_yds"):
            diff = (j[f"{m}_crps"] - j[f"{m}_crps_b"]).groupby(level=0).sum()
            cnt = j.groupby(level=0).size()
            bs = []
            gids = diff.index.values
            for _ in range(2000):
                ix = rng.integers(0, len(gids), len(gids))
                bs.append(diff.values[ix].sum() / cnt.values[ix].sum())
            res[m] = {"crps_diff_mean": float(diff.sum() / cnt.sum()), "ci90": np.quantile(bs, [.05, .95]).tolist()}
        rep["paired_vs_V0"][v] = res
    ru = r[r.kind == "rush"]
    if len(ru):
        rep["rushing"] = {m: _metrics(ru, m) for m in ("carries", "rush_yds")}
        rep["rushing_by_pos"] = {p: {m: _metrics(x, m) for m in ("carries", "rush_yds")} for p, x in ru.groupby("pos")}
    rep["n_games"] = int(r.game_id.nunique())
    json.dump(rep, open(out, "w"), indent=1)
    return rep


def prefit_role(weeks, out):
    """Fit the player-game role concentration a (Dirichlet over players) from allocation predictions."""
    T = D.targets()
    snaps = D.snaps()
    pos = D.positions()
    R = D.rushes()
    O, S, N = [], [], []
    for season, week in weeks:
        g = week_games(season, week)
        if g.empty:
            continue
        ctx = Context(g.game_date.min(), role_a=1e6)
        for gm in g.itertuples(index=False):
            for tm in (gm.home, gm.away):
                qb, rec, _ = actives_for(gm.game_id, tm, T, R, snaps, pos)
                if qb is None:
                    continue
                pl, share, *_ = allocation(ctx.T[ctx.T.posteam == tm], tm, ctx.cutoff, rec, pos, ctx.posprof, AllocParams())
                gt = T[(T.game_id == gm.game_id) & (T.posteam == tm)]
                cnt = gt.receiver_player_id.value_counts()
                for i, p in enumerate(pl[:-1]):
                    O.append(cnt.get(p, 0)); S.append(share[i]); N.append(len(gt))
    a = role_concentration(np.array(O, float), np.array(S), np.array(N, float))
    json.dump({"role_a": a, "player_games": len(O), "weeks": weeks}, open(out, "w"), indent=1)
    print("role_a", a, len(O))
    return a


def _weeks(specs):
    out = []
    for s in specs:
        season, rng_ = s.split(":")
        a, b = rng_.split("-")
        out += [(int(season), w) for w in range(int(a), int(b) + 1)]
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("run"); p.add_argument("--weeks", nargs="+"); p.add_argument("--n", type=int, default=4000)
    p.add_argument("--out"); p.add_argument("--variants", nargs="*")
    q = sub.add_parser("report"); q.add_argument("--rows"); q.add_argument("--out")
    f = sub.add_parser("prefit-role"); f.add_argument("--weeks", nargs="+"); f.add_argument("--out")
    a = ap.parse_args(argv)
    if a.cmd == "run":
        os.makedirs(os.path.dirname(a.out), exist_ok=True)
        run(_weeks(a.weeks), a.n, a.out, a.variants)
    elif a.cmd == "report":
        print(json.dumps(report(a.rows, a.out)["overall"], indent=1))
    elif a.cmd == "prefit-role":
        prefit_role(_weeks(a.weeks), a.out)


if __name__ == "__main__":
    main()
