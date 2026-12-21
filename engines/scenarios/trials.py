"""Walk-forward trial store: every simulated realization of every game, from three native engines.

The existing DOOE walk-forward (engines.dooe.walkforward) keeps only summaries (mean, p10, p90, CRPS, PIT). The
scenario layer needs the trials themselves, because a scenario is a property of one shared realization (score
path, possessions, clock, every player's line in that same trial). This runner re-uses the DOOE walk-forward
inputs exactly (same cutoff = first kickoff date of the week, same snap-based active sets, same Params fit) and
stores per-trial arrays.

Three native simulation methods, each run on the same game with its own seed and its own receipt:
  dooe   engines.dooe.engine.simulate            snap-by-snap joint possession sim (both offenses, one clock,
                                                 4th-down / punt / FG / PAT / 2pt / OT, latent shocks)
  sp     engines.spatial.sim.simulate_game       NegBin team volume x spatial zone allocation, margin-driven
  bp     sim.sunday_slate_engine._simulate       drive-by-drive play-by-play sim built on the learning blueprint
                                                 (2026 only: the blueprint is built from 2026 data; weeks >= 6)
None of them is a recalibration of another.

Leakage rules (checked, not assumed):
  * DOOE / spatial fits: game_date < cutoff (cutoff = earliest game date of the week).
  * Blueprint: avail_ts < first kickoff - 1 minute (analytics.pit_data).
  * Active sets: players with offensive snaps in the game (known at inactives, ~90 min pre-kickoff). The starting
    QB is the passer with the most attempts in the game: a mid-game QB injury is therefore "known". Documented.
  * nflverse spread_line / total_line are near-closing numbers. They are stored only as a benchmark; DOOE does not
    read them. The spatial method and the blueprint method do read spread_line (script input), as they do live.

    python -m engines.scenarios.trials run --weeks 2025:10-18 2026:4-12 --n 2000 --bp-n 300 --out runs/scenarios_wf
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import time

import numpy as np

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
DOOE_TEAM = ("points", "possessions", "plays", "dropbacks", "targets", "pass_att", "designed", "scrambles", "sacks",
             "rz_poss", "off_td", "third_att", "third_conv", "top_sec", "punts", "fg_att", "ints", "fumbles",
             "rec_yds", "rush_yds", "kneels", "spikes", "untargeted")
METHOD_CODE = {
    "dooe": ["engines/dooe/engine.py", "engines/dooe/models.py", "engines/dooe/data.py", "engines/dooe/build.py"],
    "sp": ["engines/spatial/sim.py", "engines/spatial/build.py"],
    "bp": ["sim/pbp_sim.py", "sim/sunday_slate_engine.py", "analytics/learning_blueprint.py"],
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def code_hash(method):
    h = hashlib.sha256()
    for rel in METHOD_CODE[method]:
        h.update(rel.encode())
        h.update(sha256_file(os.path.join(REPO, rel)).encode())
    return h.hexdigest()


def git_head():
    try:
        return subprocess.check_output(["git", "-C", REPO, "rev-parse", "HEAD"], text=True).strip()
    except Exception:  # noqa: BLE001
        return None


def arrays_hash(arrs: dict, prefix: str) -> str:
    h = hashlib.sha256()
    for k in sorted(k for k in arrs if k.startswith(prefix)):
        a = np.ascontiguousarray(arrs[k])
        h.update(k.encode())
        h.update(str(a.dtype).encode())
        h.update(str(a.shape).encode())
        h.update(a.tobytes())
    return h.hexdigest()


def _bp_week(season, week, games, n, seed):
    """Blueprint method for one week: {game_id: (team_points{team: arr}, box{gsis: {stat: arr}}, seconds)}."""
    import pandas as pd
    from analytics import pit_data as PD
    from analytics.learning_blueprint import Blueprint
    from reasoning.edge_backtest import game_ctx
    from reasoning.matchup_reasoner import reason_game
    from sim.pbp_sim import Pools
    from sim.sunday_slate_engine import _simulate
    plays = PD.plays_2026()
    g = PD.games()
    g = g[(g.season == season) & (g.game_type == "REG") & (g.week == week)]
    if g.empty:
        return {}
    as_of = g.kickoff_ts.min() - pd.Timedelta(minutes=1)
    bp = Blueprint.build(as_of)
    bp.check_before(g.kickoff_ts.min())
    pools = Pools(bp.as_of)
    pw = plays[plays.week == week]
    out = {}
    for i, row in enumerate(g.to_dict("records")):
        if row["game_id"] not in games:
            continue
        pgm = pw[pw.game_id == row["game_id"]]
        if pgm.empty:
            continue
        t0 = time.time()
        ctx = game_ctx(row, bp, pgm)
        ctx["absent"] = PD.gameday_inactives(season, week)
        edges = reason_game(bp, ctx, rel={})
        _, box, team = _simulate(bp, ctx, edges, pools, n, seed + i)
        out[row["game_id"]] = ({t: np.asarray(v["points"], np.float32) for t, v in team.items()},
                               {pid: {k: np.asarray(b[k], np.float32) for k in ("targets", "rec_yds", "carries",
                                                                                 "rush_yds")}
                                for pid, b in box.items() if pid not in ("OTHER", None)},
                               round(time.time() - t0, 2), str(bp.max_data_ts))
    return out


# --data-through 14: newer committed nflverse pulls (same publisher). Fits still use only game_date < cutoff, so a
# newer file adds later weeks without changing what any earlier week's fit can see.
DATA_THROUGH = {
    14: {"pbp": "data/historical/nflverse/pbp_2026_w1_14_pulled_20261216T0051ET.parquet",
         "snaps": "data/historical/nflverse/snaps_2026_pulled_20261218T1648Z.parquet",
         "ftn": "data/historical/nflverse/ftn_charting_2026_pulled_20261217T1714Z.parquet",
         "roster": "data/historical/nflverse/roster_weekly_2026_pulled_20261218T1020Z.parquet"},
}


def use_data_through(week):
    if not week:
        return
    f = DATA_THROUGH[int(week)]
    from engines.dooe import data as D
    from engines.spatial import data as SD
    D.PBP[2026] = f["pbp"]
    SD.PBP_FILES[2026] = f["pbp"]
    SD.SNAPS[2026] = f["snaps"]
    SD.FTN_FILES[2026] = f["ftn"]
    SD.ROSTER_2026 = f["roster"]


def run_week(args):
    season, week, n, bp_n, outdir, seed = args[:6]
    use_data_through(args[6] if len(args) > 6 else None)
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    from engines.dooe import data as D, models as M
    from engines.dooe.build import teams_wf
    from engines.dooe.engine import simulate, Variant
    from engines.dooe.walkforward import DOOE_VARIANTS, FITS
    from engines.spatial import data as SD
    from engines.spatial.build import Context
    from engines.spatial.sim import simulate_game
    from engines.spatial.validate import week_games
    g = week_games(season, week)
    if g.empty:
        return None
    cutoff = g.game_date.min()
    t0 = time.time()
    ctx = Context(cutoff)
    fk, kw = DOOE_VARIANTS["V4_full"]
    P = M.fit(cutoff, **FITS[fk])
    lat = M.latent_cov(cutoff, P)
    tfit = time.time() - t0
    T, R = SD.targets(), SD.rushes()
    snaps, pos = SD.snaps(), SD.positions()
    pre, _ = M.share_history(cutoff, games=list(g.game_id))
    act = D.team_games(games=set(g.game_id))
    raw = D.raw()
    max_train_date = str(raw.loc[raw.game_date < cutoff, "game_date"].max())
    assert max_train_date < cutoff, "training data reaches the cutoff"
    bp = {}
    if bp_n and season == 2026 and week >= 6:
        bp = _bp_week(season, week, set(g.game_id), bp_n, seed + 31 * week)
    head = git_head()
    games_done = []
    for gm in g.itertuples(index=False):
        tins = teams_wf(ctx, gm, pre, snaps, T, R, pos)
        if tins is None:
            continue
        fin = raw[raw.game_id == gm.game_id].sort_values("play_id")
        if not len(fin):
            continue
        last = fin.iloc[-1]
        pts = {gm.home: float(max(fin.total_home_score.max(), 0)), gm.away: float(max(fin.total_away_score.max(), 0))}
        gs = seed + (int(hashlib.md5(gm.game_id.encode()).hexdigest(), 16) % 100_000)
        arr, rec = {}, {}
        t1 = time.time()
        s = simulate(P, lat, tins[gm.home], tins[gm.away], n, gs, Variant(name="V4_full", **kw))
        rec["dooe"] = dict(seconds=round(time.time() - t1, 2), seed=gs, n=n, variant="V4_full")
        arr["dooe_half_margin_home"] = np.asarray(s["half_margin_home"], np.float32)
        for side, tm in (("h", gm.home), ("a", gm.away)):
            o = s[tm]
            for k in DOOE_TEAM:
                arr[f"dooe_{side}_{k}"] = np.asarray(o[k], np.float32)
            arr[f"dooe_{side}_p_targets"] = o["p_targets"]
            arr[f"dooe_{side}_p_rec_yds"] = o["p_rec_yds"]
            arr[f"dooe_{side}_p_carries"] = o["p_carries"]
            arr[f"dooe_{side}_p_rush_yds"] = o["p_rush_yds"]
            arr[f"dooe_{side}_p_rec"] = o["p_rec"]
            arr[f"dooe_{side}_p_rec_td"] = o["p_rec_td"]
            arr[f"dooe_{side}_p_rush_td"] = o["p_rush_td"]
        # spatial: margin from the (near-closing) spread, as in the DOOE walk-forward SP_V0
        spr = act.loc[(act.game_id == gm.game_id) & (act.posteam == gm.home), "spread_line"]
        mu_home = float(spr.iloc[0]) if len(spr) and np.isfinite(spr.iloc[0]) else 1.5
        t1 = time.time()
        sp = simulate_game(tins[gm.home].spec, tins[gm.away].spec, mu_home, ctx.vol.margin_sd, n, gs + 1)
        rec["sp"] = dict(seconds=round(time.time() - t1, 2), seed=gs + 1, n=n, margin_mu_home=mu_home)
        arr["sp_margin_home"] = np.asarray(sp["margin_home"], np.float32)
        for side, tm in (("h", gm.home), ("a", gm.away)):
            o = sp[tm]
            arr[f"sp_{side}_targets"] = o["N_pass"]
            arr[f"sp_{side}_designed"] = o["N_rush"]
            arr[f"sp_{side}_p_targets"] = o["targets"]
            arr[f"sp_{side}_p_rec_yds"] = o["rec_yds"]
            arr[f"sp_{side}_p_carries"] = o["carries"]
            arr[f"sp_{side}_p_rush_yds"] = o["rush_yds"]
        meta = dict(game_id=gm.game_id, season=season, week=week, cutoff=cutoff, max_train_date=max_train_date,
                    home=gm.home, away=gm.away, points=pts, final_margin_home=pts[gm.home] - pts[gm.away],
                    half_margin_home=None, git_head=head, players={}, rushers={}, qb={}, coach={}, actual={})
        h1 = fin[fin.qtr <= 2]
        if len(h1):
            meta["half_margin_home"] = float(h1.total_home_score.max() - h1.total_away_score.max())
        for side, tm in (("h", gm.home), ("a", gm.away)):
            sp_ = tins[tm].spec
            meta["players"][side] = list(sp_.players)
            meta["rushers"][side] = list(sp_.rushers)
            meta["qb"][side] = tins[tm].qb
            meta["coach"][side] = tins[tm].coach
            ar = act[(act.game_id == gm.game_id) & (act.posteam == tm)]
            meta["actual"][side] = {k: float(ar.iloc[0][k]) for k in ("possessions", "plays", "targets", "designed",
                                                                       "pass_att", "rz_poss", "off_td", "top_sec",
                                                                       "dropbacks", "third_att", "third_conv")} \
                if len(ar) else {}
            if len(ar):
                meta["actual"][side]["points"] = pts[tm]
                meta["spread_line_home"] = float(ar.iloc[0].spread_line) if np.isfinite(ar.iloc[0].spread_line) else None
                meta["total_line"] = float(ar.iloc[0].total_line) if np.isfinite(ar.iloc[0].total_line) else None
        gt, gr = T[T.game_id == gm.game_id], R[R.game_id == gm.game_id]
        meta["player_actual"] = {
            "targets": gt.groupby("receiver_player_id").size().astype(float).to_dict(),
            "rec_yds": gt.groupby("receiver_player_id").yds.sum().astype(float).to_dict(),
            "carries": gr.groupby("rusher_player_id").size().astype(float).to_dict(),
            "rush_yds": gr.groupby("rusher_player_id").yds.sum().astype(float).to_dict()}
        if gm.game_id in bp:
            tp, box, sec, mdt = bp[gm.game_id]
            rec["bp"] = dict(seconds=sec, seed=seed + 31 * week, n=bp_n, blueprint_max_data_ts=mdt)
            for side, tm in (("h", gm.home), ("a", gm.away)):
                key = tm if tm in tp else next((k for k in tp if k != (gm.away if side == "h" else gm.home)), None)
                if key in tp:
                    arr[f"bp_{side}_points"] = tp[key]
            ids = sorted(box)
            meta["bp_players"] = ids
            for st in ("targets", "rec_yds", "carries", "rush_yds"):
                arr[f"bp_p_{st}"] = np.stack([box[p][st] for p in ids], 1) if ids else np.zeros((bp_n, 0), np.float32)
        for m in rec:
            rec[m].update(method=m, code_sha256=code_hash(m), git_head=head, output_sha256=arrays_hash(arr, f"{m}_"),
                          cutoff=cutoff)
        meta["receipts"] = rec
        np.savez_compressed(os.path.join(outdir, f"{gm.game_id}.npz"), **arr)
        with open(os.path.join(outdir, f"{gm.game_id}.json"), "w") as f:
            json.dump(meta, f, default=float)
        games_done.append(gm.game_id)
    man = dict(season=season, week=week, cutoff=cutoff, games=games_done, fit_seconds=round(tfit, 1),
               seconds=round(time.time() - t0, 1), n=n, bp_n=bp_n if bp else 0)
    json.dump(man, open(os.path.join(outdir, f"manifest_{season}_{week:02d}.json"), "w"))
    print(man, flush=True)
    return man


def verify_receipts(outdir, game_id) -> dict:
    """Recompute every method's output hash from the stored trials and compare with its receipt."""
    meta = json.load(open(os.path.join(outdir, f"{game_id}.json")))
    z = dict(np.load(os.path.join(outdir, f"{game_id}.npz")))
    res = {}
    for m, r in meta["receipts"].items():
        ok_out = arrays_hash(z, f"{m}_") == r["output_sha256"]
        ok_n = all(z[k].shape[0] == r["n"] for k in z if k.startswith(f"{m}_"))
        res[m] = dict(output_hash_ok=ok_out, trials_ok=ok_n, code_matches_current=code_hash(m) == r["code_sha256"],
                      verified=bool(ok_out and ok_n))
    return res


def main(argv=None):
    from engines.dooe.walkforward import _weeks
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd")
    p = sub.add_parser("run")
    p.add_argument("--weeks", nargs="+", required=True)
    p.add_argument("--n", type=int, default=2000)
    p.add_argument("--bp-n", type=int, default=300)
    p.add_argument("--out", required=True)
    p.add_argument("--procs", type=int, default=3)
    p.add_argument("--seed", type=int, default=20261221)
    p.add_argument("--data-through", type=int, choices=sorted(DATA_THROUGH), help="use newer committed 2026 pulls")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    jobs = [(s, w, a.n, a.bp_n, a.out, a.seed, a.data_through) for s, w in _weeks(a.weeks)
            if not os.path.exists(os.path.join(a.out, f"manifest_{s}_{w:02d}.json"))]
    if a.procs > 1:
        import multiprocessing as mp
        with mp.get_context("fork").Pool(a.procs, maxtasksperchild=1) as pool:
            for _ in pool.imap_unordered(run_week, jobs):
                pass
    else:
        for j in jobs:
            run_week(j)


if __name__ == "__main__":
    main()
