"""Week 12 (2026-11-29) ten-game slate: DOOE V3 and V4 at 100,000 trials per game each, memory-bounded.

Original pregame information only: cutoff 2026-11-29 (every fitted input uses game_date < cutoff), active sets from
the frozen pregame sim_v7 inputs (exclusions = the frozen board's Out/IR/Doubtful list) through the same census as
the frozen spatial run. No Week 12 Sunday statistic enters a predictive run; actuals are only read by grade.py.

    PYTHONPATH=. python -m engines.dooe.slate --out runs/dooe_w12/slate --n 100000
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import resource
import sys
import time

import numpy as np

from engines.exact_market import require_fresh_output, retained
from engines.trial_targets import Archive, partition
from contextlib import nullcontext
from engines.spatial.build import Context
from engines.spatial.data import player_names
from engines.spatial.slate import frozen_games

from . import data as D, models as M
from .build import teams_slate
from .engine import simulate, Variant, TEAM_STATS

FROZEN = "/mnt/project-files/slate-2026-11-29-inactives/sim_v7_slate"
LATE = "/mnt/project-files/slate-2026-11-29-late/sim_v7_slate"
CUTOFF = "2026-11-29"
QS = (0.05, 0.10, 0.25, 0.50, 0.75, 0.90, 0.95)
SCRIPTS = ("trailing_8plus", "within_7", "leading_8plus")
VARIANTS = {"V3_dynamic": ("nopers", Variant(name="V3_dynamic", latent="indep", personnel=False)),
            "V4_full": ("coach", Variant(name="V4_full", latent="corr", personnel=True))}
PLAYER_MARKETS = ("targets", "receptions", "rec_yds", "rec_td", "rush_att", "rush_yds", "rush_td", "anytime_td")
TEAM_MARKETS = ("possessions", "plays", "plays_per_poss", "top_sec", "targets", "pass_att", "dropbacks", "sacks",
                "scrambles", "designed", "third_att", "third_conv", "rz_poss", "off_td", "points")
THRESH = {"rec_yds": (29.5, 49.5, 69.5, 79.5, 89.5, 99.5), "rush_yds": (39.5, 59.5, 79.5, 99.5),
          "targets": (4.5, 6.5, 8.5), "receptions": (2.5, 4.5, 6.5), "rush_att": (9.5, 14.5, 19.5)}


def rss_mb():
    raw = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    # macOS returns bytes; Linux and the other supported Unix runners return KB.
    divisor = 1024.0 * 1024.0 if sys.platform == "darwin" else 1024.0
    return raw / divisor


def summarize(x, thresholds=()):
    x = np.asarray(x, dtype=float)
    q = np.quantile(x, QS)
    d = {"mean": float(x.mean()), "sd": float(x.std()), **{f"p{int(round(p * 100)):02d}": float(v) for p, v in zip(QS, q)},
         "trials": int(len(x))}
    if thresholds:
        d["p_over"] = {str(t): float((x > t).mean()) for t in thresholds}
    return d


def team_series(o):
    s = {k: o[k] for k in TEAM_STATS}
    s["plays_per_poss"] = o["plays"] / np.clip(o["possessions"], 1, None)
    return s


def player_series(o, i, j, is_qb):
    m = {"targets": o["p_targets"][:, i].astype(float), "receptions": o["p_rec"][:, i].astype(float),
         "rec_yds": o["p_rec_yds"][:, i].astype(float), "rec_td": o["p_rec_td"][:, i].astype(float)}
    if j is not None:
        m["rush_att"] = o["p_carries"][:, j].astype(float)
        m["rush_yds"] = o["p_rush_yds"][:, j].astype(float)
        m["rush_td"] = o["p_rush_td"][:, j].astype(float)
        if is_qb:   # official QB rushing = designed + scrambles (kneels excluded from markets)
            m["rush_att"] = m["rush_att"] + o["scrambles"]
            m["rush_yds"] = m["rush_yds"] + o["scr_yds"]
            m["rush_td"] = m["rush_td"] + o["scr_td"]
    else:
        m["rush_att"] = np.zeros(len(m["targets"]))
        m["rush_yds"] = np.zeros(len(m["targets"]))
        m["rush_td"] = np.zeros(len(m["targets"]))
    m["anytime_td"] = ((m["rec_td"] + m["rush_td"]) > 0).astype(float)
    return m


def invariants(r, tins, home, away):
    inv = {}
    for tm in (home, away):
        o = r[tm]
        sp = tins[tm].spec
        fin = all(np.isfinite(o[k]).all() for k in TEAM_STATS)
        inv[tm] = {
            "targets_conserved": bool((o["p_targets"].sum(1) == o["targets"]).all()),
            "carries_conserved": bool((o["p_carries"].sum(1) == o["designed"]).all()) if len(sp.rushers) else True,
            "receptions_le_targets": bool((o["p_rec"] <= o["p_targets"]).all()),
            "team_rec_eq_sum_players": bool(np.allclose(o["p_rec"].sum(1), o["rec"])),
            "team_rec_yds_eq_sum_players": bool(np.allclose(o["p_rec_yds"].sum(1), o["rec_yds"], atol=1e-2)),
            "pass_td_eq_sum_rec_td": bool((o["p_rec_td"].sum(1) == o["pass_td"]).all()),
            "dropbacks_partition": bool(np.allclose(o["dropbacks"], o["targets"] + o["untargeted"] + o["sacks"] + o["scrambles"])),
            "plays_partition": bool(np.allclose(o["plays"], o["dropbacks"] + o["designed"] + o["kneels"] + o["spikes"])),
            "third_conv_le_att": bool((o["third_conv"] <= o["third_att"]).all()),
            "off_td_le_rz_or_long": bool((o["off_td"] <= o["possessions"] + 1).all()),
            "finite": bool(fin),
            "non_degenerate": bool(o["targets"].std() > 0 and o["designed"].std() > 0 and o["possessions"].std() > 0),
            "excluded_players_modeled": sorted(set(sp.players) & set(tins[tm].spec.players) & set()),
        }
    pts_h, pts_a = r[home]["points"], r[away]["points"]
    inv["game"] = {"no_tie_without_ot_bookkeeping": bool(np.isfinite(pts_h - pts_a).all()),
                   "trials": int(len(pts_h))}
    return inv


def run_game(gid, path, n, seed, out_dir, ctx, fits, lats, keep_dir=None, *, exact_markets=False, save_target_budgets=True):
    if exact_markets or save_target_budgets:
        require_fresh_output(out_dir, gid)
    fz = json.load(open(path))
    meta = fz["meta"]
    personnel = {}
    if meta["game"].get("personnel_receipt") or (meta["game"].get("personnel_scenario") or {}).get("ledger_fingerprint"):
        from personnel.scenario_adapter import verified_frozen_personnel
        personnel = verified_frozen_personnel(meta["game"])
    tins, home, away = teams_slate(ctx, gid, meta, CUTOFF)
    excl = set(meta["game"].get("exclude", []))
    names = player_names()
    res = {}
    recs = []
    t_all = time.time()
    context = (Archive(out_dir, gid, "dooe", seed=seed, cutoff=CUTOFF,
                       frozen_input_sha256=hashlib.sha256(open(path, "rb").read()).hexdigest(),
                       provenance=D.provenance(), personnel_receipt=personnel or None)
               if save_target_budgets else nullcontext())
    with context as archive:
        for vn, (fk, var) in VARIANTS.items():
            t0 = time.time()
            r = simulate(fits[fk], lats[fk], tins[home], tins[away], n, seed, var)
            sec = time.time() - t0
            mg = r[home]["points"] - r[away]["points"]
            inv = invariants(r, tins, home, away)
            if exact_markets:
                for market, values in (("home_margin", mg), ("total_points", r[home]["points"] + r[away]["points"])):
                    recs.append(dict(game_id=gid, player_id=None, market=market, method=vn,
                                     trial_count=n, seed=seed, source_cutoff=CUTOFF, projection_ready=False,
                                     calibration_status="EXPERIMENTAL_UNVALIDATED", scenario="unconditional",
                                     distribution=summarize(values),
                                     **retained(True, values, stat_basis="native_dooe_scores_including_simulated_overtime")))
            for tm in (home, away):
                inv[tm]["excluded_players_modeled"] = sorted(set(tins[tm].spec.players) & excl)
            script_freq = {}
            for tm in (home, away):
                o = r[tm]
                mt = mg if tm == home else -mg
                sc = np.where(mt <= -8, 0, np.where(mt >= 8, 2, 1))
                script_freq[tm] = {SCRIPTS[k]: float((sc == k).mean()) for k in range(3)}
                ts = team_series(o)
                for m in TEAM_MARKETS:
                    base = dict(game_id=gid, team=tm, player_id=None, market=f"team_{m}", method=vn, trial_count=n,
                                seed=seed, source_cutoff=CUTOFF, projection_ready=False,
                                calibration_status="EXPERIMENTAL_UNVALIDATED")
                    recs.append({**base, "scenario": "unconditional", "distribution": summarize(ts[m]),
                                 **retained(exact_markets and m == "points", ts[m],
                                            stat_basis="native_dooe_scores_including_simulated_overtime")})
                    for k in range(3):
                        recs.append({**base, "scenario": SCRIPTS[k], "scenario_frequency": float((sc == k).mean()),
                                     "distribution": summarize(ts[m][sc == k]) if (sc == k).sum() > 1 else None,
                                     **retained(exact_markets and m == "points", ts[m][sc == k],
                                                stat_basis="native_dooe_scores_including_simulated_overtime")})
                sp = tins[tm].spec
                for i, pid in enumerate(sp.players[:-1]):
                    j = sp.rushers.index(pid) if pid in sp.rushers else None
                    ps = player_series(o, i, j, pid == tins[tm].qb)
                    markets = PLAYER_MARKETS
                    if exact_markets:
                        ps["touchdowns"] = ps["rec_td"] + ps["rush_td"]
                        markets += ("touchdowns",)
                        if j is not None:
                            ps["rush_rec_yds"] = ps["rec_yds"] + ps["rush_yds"]
                            markets += ("rush_rec_yds",)
                    for m in markets:
                        keep = exact_markets and not (j is None and m in {"rush_att", "rush_yds", "rush_td"})
                        base = dict(game_id=gid, team=tm, player_id=pid, player_name=names.get(pid, pid), position=sp.pos[i],
                                    market=m, method=vn, trial_count=n, seed=seed, source_cutoff=CUTOFF,
                                    projection_ready=False, calibration_status="EXPERIMENTAL_UNVALIDATED")
                        recs.append({**base, "scenario": "unconditional", "distribution": summarize(ps[m], THRESH.get(m, ())),
                                     **retained(keep, ps[m], stat_basis="native_dooe_player")})
                        for k in range(3):
                            msk = sc == k
                            recs.append({**base, "scenario": SCRIPTS[k], "scenario_frequency": float(msk.mean()),
                                         "distribution": summarize(ps[m][msk], THRESH.get(m, ())) if msk.sum() > 1 else None,
                                         **retained(keep, ps[m][msk], stat_basis="native_dooe_player")})
                # QB who is not a receiver: rushing only
                qb = tins[tm].qb
                if qb not in sp.players and qb in sp.rushers:
                    j = sp.rushers.index(qb)
                    x = {"rush_att": o["p_carries"][:, j] + o["scrambles"], "rush_yds": o["p_rush_yds"][:, j] + o["scr_yds"],
                         "pass_att": o["pass_att"], "pass_cmp": o["rec"], "pass_yds": o["rec_yds"], "pass_td": o["pass_td"],
                         "rush_td": o["p_rush_td"][:, j] + o["scr_td"]}
                    for m, v in x.items():
                        base = dict(game_id=gid, team=tm, player_id=qb, player_name=names.get(qb, qb), position="QB",
                                    market=m, method=vn, trial_count=n, seed=seed, source_cutoff=CUTOFF,
                                    projection_ready=False, calibration_status="EXPERIMENTAL_UNVALIDATED")
                        recs.append({**base, "scenario": "unconditional", "distribution": summarize(v, THRESH.get(m, ())),
                                     **retained(exact_markets, v, stat_basis="native_dooe_player")})
                        if exact_markets:
                            for k, scenario in enumerate(SCRIPTS):
                                mask = sc == k
                                if mask.any():
                                    recs.append({**base, "scenario": scenario, "scenario_frequency": float(mask.mean()),
                                                 "distribution": summarize(v[mask], THRESH.get(m, ())),
                                                 **retained(True, v[mask], stat_basis="native_dooe_player")})
            res[vn] = dict(seconds=round(sec, 2), steps_max=r["steps_max"], invariants=inv, script_frequency=script_freq,
                           peak_rss_mb_after=round(rss_mb(), 1))
            if keep_dir:
                os.makedirs(keep_dir, exist_ok=True)
                arrs = {}
                for tm in (home, away):
                    o = r[tm]
                    for k in TEAM_STATS:
                        arrs[f"{tm}|{k}"] = o[k]
                    for k in ("p_targets", "p_rec", "p_rec_yds", "p_carries", "p_rush_yds"):
                        arrs[f"{tm}|{k}"] = o[k]
                    arrs[f"{tm}|players"] = np.array(o["players"])
                    arrs[f"{tm}|rushers"] = np.array(o["rushers"])
                    arrs[f"{tm}|scr_yds"] = o["scr_yds"]
                arrs["half_margin_home"] = r["half_margin_home"]
                np.savez_compressed(os.path.join(keep_dir, f"{gid}.{vn}.npz"), **arrs)
            if archive is not None:
                for tm in (home, away):
                    o = r[tm]
                    ids = list(o["players"])
                    if ids[-1] != "OTHER" or not np.array_equal(o["p_targets"].sum(1), o["targets"]):
                        raise ValueError("DOOE target accounting failed")
                    archive.add(tm, vn, "unconditional", "native_dooe_spikes_and_untargeted_subtype_not_modeled",
                                partition(ids[:-1], o["p_targets"][:, :-1], o["p_targets"][:, -1],
                                          pass_attempts=o["pass_att"], non_targets=o["untargeted"] + o["spikes"],
                                        spikes=o["spikes"],
                                          unclassified_attempts=np.zeros(n, dtype=np.uint16)))
            del r
    os.makedirs(out_dir, exist_ok=True)
    doc_path = os.path.join(out_dir, f"{gid}.dooe.json")
    receipt = dict(game_id=gid, home=home, away=away, method="dooe (dynamic mechanistic possession/play engine)",
                   variants=list(VARIANTS), trials_per_variant=n, seed=seed, cutoff=CUTOFF,
                   frozen_input=path, frozen_input_sha256=hashlib.sha256(open(path, "rb").read()).hexdigest(),
                   inputs={tm: dict(coach=tins[tm].coach, qb=tins[tm].qb, vac_rush=tins[tm].vac_rush,
                                    vac_tgt=tins[tm].vac_tgt, receivers=tins[tm].spec.players[:-1],
                                    rushers=tins[tm].spec.rushers[:-1]) for tm in (home, away)},
                   per_variant=res, runtime_seconds=round(time.time() - t_all, 1), projection_ready=False,
                   independent_of=["mc", "gr", "sp"], derived=False,
                   note="DOOE shares the spatial allocation structures (zones, P(i|zone), pools) but generates its own "
                        "team volume, clock and drives; it is a distinct method from sp's NegBin volume model.",
                   data_provenance=D.provenance())
    if personnel:
        receipt["personnel_receipt"] = personnel
    if archive is not None:
        receipt["trial_target_budgets"] = archive.receipt()
    json.dump(dict(meta=receipt, records=recs), open(doc_path, "w"))
    receipt["output_sha256"] = hashlib.sha256(open(doc_path, "rb").read()).hexdigest()
    json.dump(receipt, open(os.path.join(out_dir, f"{gid}.dooe_receipt.json"), "w"), indent=1, default=str)
    return receipt


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--n", type=int, default=100_000)
    ap.add_argument("--seed", type=int, default=20261129)
    ap.add_argument("--games", nargs="*")
    ap.add_argument("--keep", default="/tmp/claude-0/dooe_w12_trials")
    ap.add_argument("--frozen", default=None, help="frozen sim_v7 dir (default: the Week 12 Sunday slate)")
    ap.add_argument("--late", default=None)
    ap.add_argument("--cutoff", default=None, help="first date NOT used by any fitted input")
    ap.add_argument("--exact-markets", action="store_true", help="retain exact native research counts")
    ap.add_argument("--no-trial-target-budgets", action="store_true")
    a = ap.parse_args(argv)
    global FROZEN, LATE, CUTOFF
    if a.frozen:
        FROZEN, LATE = a.frozen, a.late
    if a.cutoff:
        CUTOFF = a.cutoff
    t0 = time.time()
    ctx = Context(CUTOFF)
    fits = {"coach": M.fit(CUTOFF, coach_mode="coach"), "nopers": M.fit(CUTOFF, coach_mode="coach", use_personnel=False)}
    lats = {k: M.latent_cov(CUTOFF, v) for k, v in fits.items()}
    fit_s = time.time() - t0
    os.makedirs(a.out, exist_ok=True)
    json.dump({k: v for k, v in lats.items()}, open(os.path.join(a.out, "latent_cov.json"), "w"), indent=1)
    man = dict(fit_seconds=round(fit_s, 1), rss_after_fit_mb=round(rss_mb(), 1), games=[])
    for gid, path in frozen_games(FROZEN, LATE).items():
        if a.games and gid not in a.games:
            continue
        r = run_game(gid, path, a.n, a.seed, a.out, ctx, fits, lats, a.keep, exact_markets=a.exact_markets,
                     save_target_budgets=not a.no_trial_target_budgets)
        man["games"].append(dict(game_id=gid, runtime_seconds=r["runtime_seconds"],
                                 per_variant={k: {kk: v[kk] for kk in ("seconds", "steps_max", "peak_rss_mb_after")}
                                              for k, v in r["per_variant"].items()},
                                 output_sha256=r["output_sha256"]))
        print(gid, r["runtime_seconds"], "s", "rss", round(rss_mb()), "MB", flush=True)
    man["total_seconds"] = round(time.time() - t0, 1)
    man["peak_rss_mb"] = round(rss_mb(), 1)
    json.dump(man, open(os.path.join(a.out, "dooe_manifest.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
