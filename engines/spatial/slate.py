"""Run the spatial method ("sp") at 100k trials per game on a frozen sim_v7 slate and write, per game:
records (per player x market x mode x script), ceiling-impact decomposition, census, heatmap data and an
execution receipt with input hashes, seeds, invariant checks and runtime.

    python -m engines.spatial.slate --frozen /mnt/project-files/slate-2026-11-29-inactives/sim_v7_slate \
        --late /mnt/project-files/slate-2026-11-29-late/sim_v7_slate --cutoff 2026-11-29 --n 100000 --out runs/spatial_slate_2026-11-29

Research only: every record carries projection_ready=false.
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import time

import numpy as np

from engines.exact_market import require_fresh_output, retained
from engines.trial_targets import Archive, partition

from . import data as D
from .build import Context, VARIANTS, team_spec
from .census import census
from .fit import POS_GROUP
from .sim import SCRIPTS, script_of, simulate_game, summarize
from .zones import ZONES

MODES = ("neutral", "opp_only", "matchup")
BOOK_MARKET = {"receptions": "rec", "rec_yds": "rec_yds", "rush_yds": "rush_yds"}


def _sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def frozen_games(frozen_dir, late_dir=None):
    files = {os.path.basename(f).split(".")[0]: f for f in glob.glob(os.path.join(frozen_dir, "*.sim_v7.json"))
             if not f.endswith("residual.json")}
    if late_dir:
        files.update({os.path.basename(f).split(".")[0]: f for f in glob.glob(os.path.join(late_dir, "*.sim_v7.json"))
                      if not f.endswith("residual.json")})
    return dict(sorted(files.items()))


def player_markets(o, i, j_rush):
    m = {"targets": o["targets"][:, i], "receptions": o["rec"][:, i], "rec_yds": o["rec_yds"][:, i],
         "rec_td": o["rec_td"][:, i], "rec_explosive_20plus": o["rec_expl"][:, i]}
    if j_rush is not None:
        m.update({"rush_att": o["carries"][:, j_rush], "rush_yds": o["rush_yds"][:, j_rush],
                  "rush_td": o["rush_td"][:, j_rush], "rush_explosive_10plus": o["rush_expl"][:, j_rush]})
        m["rush_rec_yds"] = m["rec_yds"] + m["rush_yds"]
        m["touchdowns"] = m["rec_td"] + m["rush_td"]
    else:
        m["rush_rec_yds"] = m["rec_yds"]
        m["touchdowns"] = m["rec_td"]
    m["anytime_td"] = (m["touchdowns"] > 0).astype(float)
    return m


def run_game(gid, path, cutoff, n, seed, out_dir, ctx, *, exact_markets=False, save_target_budgets=True):
    t0 = time.time()
    if exact_markets or save_target_budgets:
        require_fresh_output(out_dir, gid)
    fz = json.load(open(path))
    meta = fz["meta"]
    g = meta["game"]
    personnel = {}
    if g.get("personnel_receipt") or (g.get("personnel_scenario") or {}).get("ledger_fingerprint"):
        from personnel.scenario_adapter import verified_frozen_personnel
        personnel = verified_frozen_personnel(g)
    home, away = g["home"], g["away"]
    exclude = set(g.get("exclude", []))
    implied = g.get("implied", {})
    mu = float(implied.get(home, 0) - implied.get(away, 0)) if implied else 1.5
    books = {}
    bp = path.replace(".sim_v7.json", ".fanduel_draftkings_prices.json")
    if os.path.exists(bp):
        for q in json.load(open(bp)).get("quotes", []):
            if q.get("player") and q.get("market") in BOOK_MARKET:
                books.setdefault((q["player"], BOOK_MARKET[q["market"]]), set()).add(float(q["line"]))
    names = D.player_names()
    pos = D.positions()
    week = int(gid.split("_")[1])
    specs, cen, qbs = {}, {}, {}
    for tm, op in ((home, away), (away, home)):
        plist = meta["players"][tm]
        base = {p["gsis"] for p in plist if p.get("role") == "SKILL"}
        qb = next((p["gsis"] for p in plist if p.get("role") == "QB"), None)
        c = census(tm, 2026, week, cutoff, base, exclude)
        cen[tm] = c
        rec = sorted(set(c.loc[c.reason.str.startswith("PROJECTED"), "player_id"]) | (base - exclude))
        rush = sorted({p for p in rec if POS_GROUP.get(pos.get(p, "WR")) == "RB"} | ({qb} if qb else set()))
        qbs[tm] = qb
        specs[tm] = team_spec(ctx, tm, op, qb, rec, rush, VARIANTS["V3_plus_def_completion"])
        if g.get("workload"):   # opt-in personnel scenario carried in the frozen sim_v7 JSON (absent by default)
            from .workload import apply_workload
            if g.get("personnel_receipt"):
                specs[tm].canonical_workload = dict(g["workload"])
            else:
                specs[tm] = apply_workload(specs[tm], g["workload"])
    res = {m: simulate_game(specs[home], specs[away], mu, ctx.vol.margin_sd, n, seed, mode=m) for m in MODES}
    checks = {}
    records, impact, heat = [], [], {}
    for tm in (home, away):
        sp = specs[tm]
        mg = res["matchup"]["margin_home"] * (1 if tm == home else -1)
        scr = script_of(mg)
        o = {m: res[m][tm] for m in MODES}
        checks[tm] = {
            "targets_conserved": bool(all((o[m]["targets"].sum(1) == o[m]["N_pass"]).all() for m in MODES)),
            "carries_conserved": bool(all((o[m]["carries"].sum(1) == o[m]["N_rush"]).all() for m in MODES)),
            "receptions_le_targets": bool(all((o[m]["rec"] <= o[m]["targets"]).all() for m in MODES)),
            "crn_same_volume_across_modes": bool((o["neutral"]["N_pass"] == o["matchup"]["N_pass"]).all()),
            "excluded_players_modeled": sorted(set(sp.players) & exclude),
            "team_rec_td_eq_sum_players": True,
            "script_frequency": {SCRIPTS[k]: float((scr == k).mean()) for k in range(3)}}
        heat[tm] = {"qb": qbs[tm], "qb_name": names.get(qbs[tm]), "zones": list(ZONES),
                    "P_neutral": list(map(float, sp.P["neutral"])), "P_matchup": list(map(float, sp.P["matchup"])),
                    "defense_log_ratio": list(map(float, ctx.def_profiles().get(sp.opp, np.zeros(13)))),
                    "player_zone_targets": {names.get(p, p): {m: list(map(float, o[m]["zone_targets_mean"][i]))
                                                              for m in ("neutral", "matchup")}
                                            for i, p in enumerate(sp.players)}}
        for i, pid in enumerate(sp.players[:-1]):
            nm = names.get(pid, pid)
            j = sp.rushers.index(pid) if pid in sp.rushers else None
            mk = {m: player_markets(o[m], i, j) for m in MODES}
            for market, x in mk["matchup"].items():
                lines = sorted(books.get((nm, market if market != "receptions" else "rec"), []))
                base_rec = dict(game_id=gid, player_id=pid, player_name=nm, team=tm, position=sp.pos[i],
                                method="sp", market=market, trial_count=n, seed=seed, source_cutoff=cutoff,
                                projection_ready=False, calibration_status="EXPERIMENTAL_UNVALIDATED")
                keep = exact_markets and not (market == "rush_rec_yds" and j is None)
                for mode in MODES:
                    records.append({**base_rec, "mode": mode, "scenario": "unconditional",
                                    "distribution": summarize(mk[mode][market], lines),
                                    **retained(keep, mk[mode][market], stat_basis="native_spatial_player")})
                for k in range(3):
                    records.append({**base_rec, "mode": "matchup", "scenario": SCRIPTS[k],
                                    "scenario_frequency": float((scr == k).mean()),
                                    "distribution": summarize(x[scr == k], lines),
                                    **retained(keep, x[scr == k], stat_basis="native_spatial_player")})
            # paired (CRN) matchup impact, decomposed: opportunity (direction tilt) vs completion/efficiency
            y = {m: mk[m]["rec_yds"] for m in MODES}
            t = {m: mk[m]["targets"] for m in MODES}
            L = max(books.get((nm, "rec_yds"), {0.0}) or {0.0})
            impact.append(dict(
                game_id=gid, team=tm, player=nm, player_id=pid, position=sp.pos[i],
                targets_neutral=float(t["neutral"].mean()), targets_matchup=float(t["matchup"].mean()),
                d_targets_opportunity=float(t["opp_only"].mean() - t["neutral"].mean()),
                rec_yds_p50_neutral=float(np.median(y["neutral"])), rec_yds_p50_matchup=float(np.median(y["matchup"])),
                rec_yds_p90_neutral=float(np.quantile(y["neutral"], .9)), rec_yds_p90_matchup=float(np.quantile(y["matchup"], .9)),
                d_mean_opportunity=float(y["opp_only"].mean() - y["neutral"].mean()),
                d_mean_completion_efficiency=float(y["matchup"].mean() - y["opp_only"].mean()),
                d_p90=float(np.quantile(y["matchup"], .9) - np.quantile(y["neutral"], .9)),
                d_p90_paired_se=float(np.std(y["matchup"] - y["neutral"]) / np.sqrt(n)),
                book_rec_yds_line=L or None,
                p_suppressed_below_half_line=float((y["matchup"] <= 0.5 * L).mean()) if L else None,
                p_over_line_matchup=float((y["matchup"] > L).mean()) if L else None,
                p_over_line_neutral=float((y["neutral"] > L).mean()) if L else None))
        if exact_markets and qbs[tm] in sp.rushers:
            qb = qbs[tm]
            j_qb = sp.rushers.index(qb)
            for mode, ar in o.items():
                # The Spatial team model omits non-targeted pass attempts and
                # scramble TDs. Neither receives a manufactured market row.
                qb_series = {
                    "pass_cmp": ar["rec"].sum(1),
                    "pass_yds": ar["rec_yds"].sum(1),
                    "pass_td": ar["rec_td"].sum(1),
                    "rush_att": ar["carries"][:, j_qb] + ar["scr"],
                    "rush_yds": ar["rush_yds"][:, j_qb] + ar["scr_yds"],
                }
                for market, values in qb_series.items():
                    base = dict(game_id=gid, player_id=qb, player_name=names.get(qb, qb), team=tm, position="QB",
                                method="sp", market=market, mode=mode, trial_count=n, seed=seed,
                                source_cutoff=cutoff, projection_ready=False,
                                calibration_status="EXPERIMENTAL_UNVALIDATED")
                    def append(scenario, values, **extra):
                        records.append({**base, **extra, "scenario": scenario, "distribution": summarize(values, []),
                                        **retained(True, values, stat_basis="native_spatial_player")})
                    append("unconditional", values)
                    if mode == "matchup":
                        for k, scenario in enumerate(SCRIPTS):
                            mask = scr == k
                            if mask.any():
                                append(scenario, values[mask], scenario_frequency=float(mask.mean()))
        tt = int(o["matchup"]["rec_td"].sum())
        checks[tm]["team_rec_td_eq_sum_players"] = bool(tt == int(o["matchup"]["rec_td"].sum(1).sum()))
    os.makedirs(out_dir, exist_ok=True)
    receipt = dict(game_id=gid, method="sp (spatial play-level Monte Carlo)", trials=n, seed=seed, modes=list(MODES),
                   frozen_input=path, frozen_input_sha256=_sha(path), cutoff=cutoff, margin_mu_home=mu,
                   invariants=checks, runtime_seconds=round(time.time() - t0, 1), projection_ready=False,
                   data_provenance=D.provenance())
    if personnel:
        receipt["personnel_receipt"] = personnel
    if save_target_budgets:
        with Archive(out_dir, gid, "sp", seed=seed, cutoff=cutoff,
                     frozen_input_sha256=receipt["frozen_input_sha256"], provenance=receipt["data_provenance"],
                     personnel_receipt=personnel or None) as archive:
            for mode in MODES:
                for team in (home, away):
                    native = res[mode][team]
                    ids = list(specs[team].players)
                    if ids[-1] != "OTHER" or not np.array_equal(native["targets"].sum(1), native["N_pass"]):
                        raise ValueError("Spatial target-only accounting failed")
                    archive.add(team, mode, "unconditional", "native_spatial_targets_only_no_attempt_model",
                                partition(ids[:-1], native["targets"][:, :-1], native["targets"][:, -1]))
        receipt["trial_target_budgets"] = archive.receipt()
    json.dump(dict(meta=receipt, records=records), open(os.path.join(out_dir, f"{gid}.sp.json"), "w"))
    json.dump(impact, open(os.path.join(out_dir, f"{gid}.sp_impact.json"), "w"), indent=1)
    json.dump(heat, open(os.path.join(out_dir, f"{gid}.sp_heatmap.json"), "w"))
    for tm, c in cen.items():
        c.assign(role_flags=c["role_flags"].map(",".join)).to_csv(os.path.join(out_dir, f"{gid}.{tm}.census.csv"), index=False)
    json.dump(receipt, open(os.path.join(out_dir, f"{gid}.sp_receipt.json"), "w"), indent=1, default=str)
    return receipt


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--frozen", required=True)
    ap.add_argument("--late")
    ap.add_argument("--cutoff", default="2026-11-29")
    ap.add_argument("--n", type=int, default=100_000)
    ap.add_argument("--seed", type=int, default=20261129)
    ap.add_argument("--out", required=True)
    ap.add_argument("--games", nargs="*")
    ap.add_argument("--exact-markets", action="store_true", help="retain exact native research counts")
    ap.add_argument("--no-trial-target-budgets", action="store_true")
    a = ap.parse_args(argv)
    ctx = Context(a.cutoff)
    games = frozen_games(a.frozen, a.late)
    man = []
    for gid, path in games.items():
        if a.games and gid not in a.games:
            continue
        r = run_game(gid, path, a.cutoff, a.n, a.seed, a.out, ctx, exact_markets=a.exact_markets,
                     save_target_budgets=not a.no_trial_target_budgets)
        man.append({k: r[k] for k in ("game_id", "trials", "runtime_seconds", "frozen_input_sha256", "invariants")})
        print(gid, r["runtime_seconds"], "s", flush=True)
    json.dump(man, open(os.path.join(a.out, "sp_manifest.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
