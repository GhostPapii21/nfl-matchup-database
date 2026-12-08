"""Chronological nested walk-forward for DOOE (same 266-game list as the spatial walk-forward).

For each test week W (cutoff = first kickoff date of W):
  feature construction   play / team-game tables filtered game_date < cutoff
  parameter training     DOOE Params (play selection, dropback outcomes, INT, penalties, clock, specials,
                         latent covariance), count models (league/team/V1/V2), spatial Context
  hyperparameters        fixed a priori in code (ridge lambdas, decay half-lives, latent shrink 0.5); NOT tuned
                         on any evaluation week. Ensemble weights are fitted in a separate, later step.
  evaluation             every game of W, both offenses, every variant on the SAME active sets (paired)
Rows: one per (game, offense, metric, method) at team level and per (game, player, metric, method) at player level.

    python -m engines.dooe.walkforward run --weeks 2025:10-18 2026:4-12 --n 2000 --out runs/dooe_wf --procs 4
    python -m engines.dooe.walkforward report --dir runs/dooe_wf
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import time

import numpy as np
import pandas as pd

TEAM_METRICS = ("possessions", "plays", "dropbacks", "targets", "pass_att", "sacks", "scrambles", "designed",
                "third_att", "third_conv", "rz_poss", "off_td", "top_sec", "plays_per_poss")
PLAYER_METRICS = ("targets", "rec", "rec_yds", "carries", "rush_yds")

DOOE_VARIANTS = {
    "V3_dynamic": ("nopers", dict(latent="indep", personnel=False)),
    "V4_full": ("coach", dict(latent="corr", personnel=True)),
    "V4_team_effects": ("team", dict(latent="corr", personnel=True)),
    "V4_no_defense": ("nodef", dict(latent="corr", personnel=True, use_def=False)),
    "V4_no_latent": ("coach", dict(latent="none", personnel=True)),
    "V4_indep_latent": ("coach", dict(latent="indep", personnel=True)),
    "V4_no_personnel": ("nopers", dict(latent="corr", personnel=False)),
    "V4_no_tempo": ("coach", dict(latent="corr", personnel=True, tempo=False)),
}
FITS = {"coach": dict(coach_mode="coach"), "team": dict(coach_mode="team"),
        "nodef": dict(coach_mode="coach", use_def=False), "nopers": dict(coach_mode="coach", use_personnel=False)}
COUNT_METHODS = ("league", "team", "V1", "V2")


def crps(samples, y):
    x = np.sort(np.asarray(samples, float))
    n = len(x)
    return float(np.abs(x - y).mean() - (2 * np.arange(1, n + 1) - n - 1) @ x / (n * n))


def pit(samples, y, u):
    x = np.asarray(samples, float)
    lo = (x < y).mean()
    hi = (x <= y).mean()
    return float(lo + u * (hi - lo))


def summ(x, y, u):
    x = np.asarray(x, float)
    return dict(mean=float(x.mean()), p50=float(np.median(x)), p10=float(np.quantile(x, .1)),
                p90=float(np.quantile(x, .9)), sd=float(x.std()), crps=crps(x, y), pit=pit(x, y, u), y=float(y))


def team_draws_from_sim(o):
    d = {m: o[m].astype(float) for m in ("possessions", "plays", "dropbacks", "targets", "pass_att", "sacks",
                                          "scrambles", "designed", "third_att", "third_conv", "rz_poss", "off_td",
                                          "top_sec")}
    d["plays_per_poss"] = d["plays"] / np.clip(d["possessions"], 1, None)
    return d


def run_week(args):
    season, week, n, outdir, seed = args
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    from engines.spatial import data as SD
    from engines.spatial.build import Context
    from engines.spatial.sim import simulate_game
    from engines.spatial.validate import week_games
    from . import data as D, models as M, counts as CM
    from .build import teams_wf
    from .engine import simulate, Variant
    g = week_games(season, week)
    if g.empty:
        return None
    cutoff = g.game_date.min()
    t0 = time.time()
    ctx = Context(cutoff)
    fits = {}
    lats = {}
    for k, kw in FITS.items():
        fits[k] = M.fit(cutoff, **kw)
        lats[k] = M.latent_cov(cutoff, fits[k])
    tfit = time.time() - t0
    cm = CM.CountModels(cutoff)
    T, R = SD.targets(), SD.rushes()
    snaps, pos = SD.snaps(), SD.positions()
    pre, _ = M.share_history(cutoff, games=list(g.game_id))
    act = D.team_games(games=set(g.game_id))
    act["plays_per_poss"] = act.plays / act.possessions.clip(lower=1)
    trows, prows = [], []
    rng_u = np.random.default_rng(seed + week + 100 * season)
    for gm in g.itertuples(index=False):
        tins = teams_wf(ctx, gm, pre, snaps, T, R, pos)
        if tins is None:
            continue
        gs = seed + (abs(hash(gm.game_id)) % 100_000)
        # actual player lines
        gt = T[T.game_id == gm.game_id]
        gr = R[R.game_id == gm.game_id]
        a_t = gt.groupby("receiver_player_id").agg(targets=("cmp", "size"), rec=("cmp", "sum"), rec_yds=("yds", "sum"))
        a_r = gr.groupby("rusher_player_id").agg(carries=("yds", "size"), rush_yds=("yds", "sum"))
        sims = {}
        for vn, (fk, kw) in DOOE_VARIANTS.items():
            sims[vn] = simulate(fits[fk], lats[fk], tins[gm.home], tins[gm.away], n, gs, Variant(name=vn, **kw))
        # spatial original (NegBin team volume) on the same specs
        mu_m = float(-gm.spread_line) if hasattr(gm, "spread_line") else None
        spr = act.loc[(act.game_id == gm.game_id) & (act.posteam == gm.home), "spread_line"]
        mu_home = float(spr.iloc[0]) if len(spr) and np.isfinite(spr.iloc[0]) else 1.5
        spv0 = simulate_game(tins[gm.home].spec, tins[gm.away].spec, mu_home, ctx.vol.margin_sd, n, gs)
        for tm in (gm.home, gm.away):
            ti = tins[tm]
            ar = act[(act.game_id == gm.game_id) & (act.posteam == tm)]
            if not len(ar):
                continue
            ar = ar.iloc[0]
            base = dict(season=season, week=week, game_id=gm.game_id, team=tm, opp=ti.opp, cutoff=cutoff,
                        off_spread=float(ar.off_spread) if np.isfinite(ar.off_spread) else np.nan,
                        final_margin=float(ar.final_margin), vac_rush=ti.vac_rush, vac_tgt=ti.vac_tgt)
            u = {m: rng_u.random() for m in TEAM_METRICS}
            for vn, s in sims.items():
                d = team_draws_from_sim(s[tm])
                for m in TEAM_METRICS:
                    trows.append({**base, "method": vn, "metric": m, **summ(d[m], ar[m], u[m])})
            # spatial V0 team volumes
            o = spv0[tm]
            for m, x in (("targets", o["N_pass"]), ("designed", o["N_rush"]), ("scrambles", o["scr"])):
                trows.append({**base, "method": "SP_V0", "metric": m, **summ(x, ar[m], u[m])})
            rr = np.random.default_rng(gs + 7)
            for cmn in COUNT_METHODS:
                spread = ar.off_spread if np.isfinite(ar.off_spread) else 0.0
                tot = ar.total_line if np.isfinite(ar.total_line) else 44.0
                d = cm.sample(cmn, tm, ti.opp, season, ti.coach, spread, tot, n, rr)
                d["plays_per_poss"] = d["plays"] / np.clip(d["possessions"], 1, None)
                for m in TEAM_METRICS:
                    if m in d:
                        trows.append({**base, "method": cmn, "metric": m, **summ(d[m], ar[m], u[m])})
            # player level
            sp = ti.spec
            rsh = dict(zip(sp.rushers[:-1], sp.rshare[:-1]))
            rbs = sorted([p for p in sp.rushers[:-1] if p != ti.qb], key=lambda p: -rsh[p])
            role = {p: ("lead_rb" if i == 0 else "backup_rb") for i, p in enumerate(rbs)}
            for i, pid in enumerate(sp.players[:-1]):
                pb = dict(base, player_id=pid, pos=sp.pos[i], role=role.get(pid, sp.pos[i]))
                yv = {m: float(a_t[m].get(pid, 0.0)) if pid in a_t.index else 0.0 for m in ("targets", "rec", "rec_yds")}
                uu = rng_u.random()
                for vn, s in list(sims.items()) + [("SP_V0", None)]:
                    if vn == "SP_V0":
                        ox = {"targets": o["targets"][:, i], "rec": o["rec"][:, i], "rec_yds": o["rec_yds"][:, i]}
                    else:
                        oo = s[tm]
                        ox = {"targets": oo["p_targets"][:, i], "rec": oo["p_rec"][:, i], "rec_yds": oo["p_rec_yds"][:, i]}
                    for m in ("targets", "rec", "rec_yds"):
                        prows.append({**pb, "method": vn, "metric": m, **summ(ox[m], yv[m], uu)})
            for j, pid in enumerate(sp.rushers[:-1]):
                pb = dict(base, player_id=pid, pos=sp.rpos[j], role="qb" if pid == ti.qb else role.get(pid, "other"),
                          pre_share=float(sp.rshare[j]))
                yv = {m: float(a_r[m].get(pid, 0.0)) if pid in a_r.index else 0.0 for m in ("carries", "rush_yds")}
                uu = rng_u.random()
                for vn, s in list(sims.items()) + [("SP_V0", None)]:
                    if vn == "SP_V0":
                        ox = {"carries": o["carries"][:, j], "rush_yds": o["rush_yds"][:, j]}
                    else:
                        oo = s[tm]
                        ox = {"carries": oo["p_carries"][:, j], "rush_yds": oo["p_rush_yds"][:, j]}
                    for m in ("carries", "rush_yds"):
                        prows.append({**pb, "method": vn, "metric": m, **summ(ox[m], yv[m], uu)})
    pd.DataFrame(trows).to_parquet(os.path.join(outdir, f"team_{season}_{week:02d}.parquet"))
    pd.DataFrame(prows).to_parquet(os.path.join(outdir, f"player_{season}_{week:02d}.parquet"))
    man = dict(season=season, week=week, cutoff=cutoff, games=int(len(g)), fit_seconds=round(tfit, 1),
               seconds=round(time.time() - t0, 1), n=n)
    json.dump(man, open(os.path.join(outdir, f"manifest_{season}_{week:02d}.json"), "w"))
    print(man, flush=True)
    return man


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
    p = sub.add_parser("run")
    p.add_argument("--weeks", nargs="+")
    p.add_argument("--n", type=int, default=2000)
    p.add_argument("--out")
    p.add_argument("--procs", type=int, default=4)
    p.add_argument("--seed", type=int, default=20261130)
    q = sub.add_parser("report")
    q.add_argument("--dir")
    a = ap.parse_args(argv)
    if a.cmd == "report":
        rep = report(a.dir)
        print(json.dumps({m: {k: round(v["crps"], 3) for k, v in d.items()} for m, d in rep["team"].items()}, indent=1))
        return
    if a.cmd == "run":
        os.makedirs(a.out, exist_ok=True)
        jobs = [(s, w, a.n, a.out, a.seed) for s, w in _weeks(a.weeks)
                if not os.path.exists(os.path.join(a.out, f"manifest_{s}_{w:02d}.json"))]
        if a.procs > 1:
            import multiprocessing as mp
            with mp.get_context("fork").Pool(a.procs, maxtasksperchild=1) as pool:
                for _ in pool.imap_unordered(run_week, jobs):
                    pass
        else:
            for j in jobs:
                run_week(j)



# =============================================================================================== report
def _strata(df):
    """Pregame-knowable strata (+ verified game-day weather and final margin, labelled as post-hoc strata)."""
    from . import data as D
    raw = D.raw()
    g = raw.groupby("game_id").agg(roof=("roof", "first"), temp=("temp", "first"), wind=("wind", "first"),
                                   total_line=("total_line", "first")).reset_index()
    df = df.merge(g, on="game_id", how="left")
    df["fav"] = np.where(df.off_spread > 0, "favorite", np.where(df.off_spread < 0, "underdog", "pickem"))
    df["margin_band"] = np.where(df.final_margin.abs() >= 14, "decided_14plus", "within_13")
    imp = (df.total_line + df.off_spread) / 2
    df["off_strength"] = pd.qcut(imp.rank(method="first"), 3, labels=["low_implied", "mid_implied", "high_implied"])
    oimp = (df.total_line - df.off_spread) / 2
    df["def_strength"] = pd.qcut(oimp.rank(method="first"), 3, labels=["opp_low_implied", "opp_mid", "opp_high_implied"])
    df["rb_injury"] = np.where(df.vac_rush >= 0.25, "vacated_carry_share_25plus", "no")
    df["weather"] = np.where(df.roof.isin(["dome", "closed"]), "indoors",
                             np.where((df.wind.fillna(0) >= 15) | (df.temp.fillna(60) <= 32), "outdoor_wind15_or_temp32",
                                      np.where(df.wind.isna(), "outdoor_unverified", "outdoor_mild")))
    # QB change: starting passer differs from the team's previous game; coach change: differs from 3 games earlier
    pl = D.plays()
    qb = pl[pl.is_db & pl.passer_player_id.notna()].groupby(["game_id", "posteam"]).passer_player_id.agg(lambda s: s.value_counts().index[0])
    gd = pl.groupby(["game_id", "posteam"]).agg(game_date=("game_date", "first"), coach=("coach", "first")).join(qb.rename("qb")).reset_index()
    gd = gd.sort_values("game_date")
    gd["qb_prev"] = gd.groupby("posteam").qb.shift()
    gd["coach_prev3"] = gd.groupby("posteam").coach.shift(3)
    gd["qb_change"] = np.where(gd.qb_prev.notna() & (gd.qb != gd.qb_prev), "qb_change", "same_qb")
    gd["coach_change"] = np.where(gd.coach_prev3.notna() & (gd.coach != gd.coach_prev3), "new_coach_within_3g", "same_coach")
    df = df.merge(gd[["game_id", "posteam", "qb_change", "coach_change"]].rename(columns={"posteam": "team"}),
                  on=["game_id", "team"], how="left")
    return df


def _metrics(d):
    y = d.y.values
    pitv = d.pit.values
    h = np.histogram(pitv, bins=10, range=(0, 1))[0] / max(len(pitv), 1)
    return dict(n=int(len(d)), mae_p50=float(np.abs(d.p50 - y).mean()), rmse_mean=float(np.sqrt(((d["mean"] - y) ** 2).mean())),
                bias_mean=float((d["mean"] - y).mean()), crps=float(d.crps.mean()),
                cov80=float(((y >= d.p10) & (y <= d.p90)).mean()), pit_mean=float(pitv.mean()), pit_var=float(pitv.var()),
                pit_max_decile_dev=float(np.abs(h - 0.1).max()))


def _paired(d, a, b, key="game_id", B=2000, seed=11):
    x = d[d.method == a].set_index([key, "team"] + (["player_id"] if "player_id" in d else []))
    z = d[d.method == b].set_index(x.index.names)
    j = x[["crps"]].join(z[["crps"]], rsuffix="_b", how="inner")
    if not len(j):
        return None
    diff = (j.crps - j.crps_b).groupby(level=0).sum()
    cnt = j.groupby(level=0).size()
    rng = np.random.default_rng(seed)
    ix = rng.integers(0, len(diff), (B, len(diff)))
    bs = diff.values[ix].sum(1) / cnt.values[ix].sum(1)
    lo, hi = np.quantile(bs, [.05, .95])
    return dict(diff=float(diff.sum() / cnt.sum()), ci90=[float(lo), float(hi)], n=int(len(j)),
                significant=bool(hi < 0 or lo > 0))


def report(d_dir, out=None):
    T = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(os.path.join(d_dir, "team_*.parquet")))], ignore_index=True)
    P = pd.concat([pd.read_parquet(f) for f in sorted(glob.glob(os.path.join(d_dir, "player_*.parquet")))], ignore_index=True)
    T = _strata(T)
    rep = {"n_games": int(T.game_id.nunique()), "n_team_games": int(T.groupby(["game_id", "team"]).ngroups),
           "weeks": sorted({f"{s}:{w}" for s, w in zip(T.season, T.week)}), "team": {}, "team_paired": {}, "strata": {},
           "player": {}, "player_paired": {}, "by_season": {}}
    for (m, meth), d in T.groupby(["metric", "method"]):
        rep["team"].setdefault(m, {})[meth] = _metrics(d)
    for m, d in T.groupby("metric"):
        meths = set(d.method)
        for a_, b_ in (("V4_full", "team"), ("V4_full", "V1"), ("V4_full", "V2"), ("V4_full", "league"), ("V3_dynamic", "V1"),
                       ("V4_full", "V3_dynamic"), ("V4_full", "SP_V0"), ("V2", "V1"), ("V1", "team"),
                       ("V4_team_effects", "V4_full"), ("V4_no_defense", "V4_full"), ("V4_no_latent", "V4_full"),
                       ("V4_indep_latent", "V4_full"), ("V4_no_personnel", "V4_full"), ("V4_no_tempo", "V4_full")):
            if a_ in meths and b_ in meths:
                rep["team_paired"].setdefault(m, {})[f"{a_}_minus_{b_}"] = _paired(d, a_, b_)
    for s, d in T.groupby("season"):
        rep["by_season"][int(s)] = {m: {meth: _metrics(x) for meth, x in dd.groupby("method")} for m, dd in d.groupby("metric")
                                    if m in ("targets", "dropbacks", "designed", "plays", "possessions", "off_td")}
    for col in ("fav", "margin_band", "off_strength", "def_strength", "qb_change", "rb_injury", "coach_change", "weather"):
        rep["strata"][col] = {}
        for lev, d in T[T.metric.isin(["targets", "designed", "dropbacks", "plays"])].groupby(col, observed=True):
            rep["strata"][col][str(lev)] = {m: {meth: {k: v for k, v in _metrics(x).items() if k in ("n", "mae_p50", "bias_mean", "crps")}
                                                for meth, x in dd.groupby("method") if meth in ("V4_full", "V3_dynamic", "V1", "V2", "team", "SP_V0")}
                                            for m, dd in d.groupby("metric")}
    for (m, meth), d in P.groupby(["metric", "method"]):
        rep["player"].setdefault(m, {})[meth] = _metrics(d)
        for role, x in d.groupby("role"):
            rep["player"].setdefault(f"{m}|{role}", {})[meth] = _metrics(x)
    for m, d in P.groupby("metric"):
        for a_, b_ in (("V4_full", "SP_V0"), ("V3_dynamic", "SP_V0"), ("V4_no_personnel", "V4_full"), ("V4_full", "V3_dynamic"),
                       ("V4_no_latent", "V4_full"), ("V4_team_effects", "V4_full"), ("V4_no_defense", "V4_full")):
            rep["player_paired"].setdefault(m, {})[f"{a_}_minus_{b_}"] = _paired(d, a_, b_)
        for role in ("lead_rb", "backup_rb"):
            x = d[d.role == role]
            if len(x):
                rep["player_paired"].setdefault(f"{m}|{role}", {})["V4_full_minus_SP_V0"] = _paired(x, "V4_full", "SP_V0")
                rep["player_paired"][f"{m}|{role}"]["V4_no_personnel_minus_V4_full"] = _paired(x, "V4_no_personnel", "V4_full")
    out = out or os.path.join(d_dir, "report.json")
    json.dump(rep, open(out, "w"), indent=1, default=float)
    return rep


if __name__ == "__main__":
    main()
