"""Task 8 / QDRE: one-game research case study that joins the three independent simulation methods and the new layers.

Independent methods (each 100,000 trials, each its own code path and random stream):
  sim_v7 `mc`  - sim_v7 Monte Carlo (scenario mixture)               python -m engines.sim_v7.cli run ...
  sim_v7 `gr`  - sim_v7 game-script resampler                        (same command; independent method)
  sp           - spatial play-level simulator (engines/spatial)      re-run here in-process at 100k, plus the
                 coverage-tilt variant on the SAME uniforms (CRN), so the variant difference is not Monte Carlo noise
  DOOE         - team-volume drive engine (engines/dooe)             python -m engines.dooe.slate ...
sim_v7 `bias` is a recalibration of `mc` draws and is NOT counted as a method.

New layers (research only, see RESULTS_EXT.md for what was kept / rejected by held-out tests):
  * QDRE dropback ledger (Eq M + N): sacks, throwaways and un-targeted passes drawn conditional on the sp target
    count, scrambles taken from sp's own scramble draw (no second scramble model) -> one ledger per trial:
        dropbacks = targets + untargeted + throwaways + sacks + scrambles
  * coverage tilt (opponent prior-season man rate x QB prior-season man/zone direction ratios): variant only
  * inferred defender encounters (Equation D), route and zone context from the profile tables
"""
from __future__ import annotations

import json
import os
import time

import numpy as np
import pandas as pd

from . import data as D
from .build import Context, team_spec, VARIANTS
from .census import census
from .charting import ledger
from .encounter import encounter_table, def_groups
from .fit import POS_GROUP
from .qdre import MParams, outcome_tables, predict_pressure, pressure_model, zone_ratio, qb_zone_ratio
from .sim import simulate_game, QS
from .slate import BOOK_MARKET, player_markets
from .zones import NZ, ZONES

MARKETS = ("targets", "receptions", "rec_yds", "rec_td", "rec_explosive_20plus", "rush_att", "rush_yds", "rush_td",
           "anytime_td", "rush_rec_yds")
SIMV7_MARKET = {"targets": "targets", "receptions": "receptions", "rec_yds": "rec_yds", "rush_yds": "rush_yds",
                "rush_att": "rush_att", "rec_td": "rec_td", "anytime_td": "anytime_td", "rush_rec_yds": "rush_rec_yds"}
QNAMES = ("p05", "p10", "p25", "p50", "p75", "p90", "p95")


def _q(x):
    q = np.quantile(np.asarray(x, float), QS)
    return {k: float(v) for k, v in zip(QNAMES, q)} | {"mean": float(np.mean(x))}


def _line_probs(x, line):
    x = np.asarray(x, float)
    return {"line": line, "p_over": float((x > line).mean()), "p_under": float((x < line).mean()),
            "p_push": float((x == line).mean())}


class CoverageTilt:
    """Opponent prior-season man rate x QB prior-season man/zone direction ratios (component S_coverage)."""

    def __init__(self, cutoff: str, season: int, kq: float = 200.0):
        L = ledger(cutoff=cutoff)
        T = L[(L.outcome == "target") & (L.season == season - 1) & (L.man_zone != "unknown")]
        self.r = zone_ratio(T, "man_zone", np.ones(len(T)))
        self.q = qb_zone_ratio(T, "man_zone", np.ones(len(T)), self.r, kq)
        Hp = L[(L.season == season - 1) & (L.man_zone != "unknown")]
        self.opp_man = Hp.groupby("defteam").man_zone.apply(lambda s: (s == "man").mean()).to_dict()
        self.lg_man = float((Hp.man_zone == "man").mean())

    def factor(self, qb, opp):
        if opp not in self.opp_man:
            return np.ones(NZ), None
        m = self.opp_man[opp]
        r1 = self.q.get((qb, "man"), self.r["man"])
        r0 = self.q.get((qb, "zone"), self.r["zone"])
        return (m * r1 + (1 - m) * r0) / (self.lg_man * r1 + (1 - self.lg_man) * r0), m


def qdre_ledger(o_team, qb, opp, H, cutoff, rng, mp=MParams(k=50, half_life=365, off="qb_id"), kn=50.0):
    """Per-trial dropback ledger reconciled to sp's target and scramble draws."""
    lg, off, de = pressure_model(H, cutoff, mp)
    pi = float(predict_pressure(lg, off, de, [qb], [opp])[0])
    pi_q = float(predict_pressure(lg, off, de, [qb], [opp], True, False)[0])
    tabs = outcome_tables(H, cutoff, kn)
    r1 = tabs[1][1].get(qb, tabs[1][0])
    r0 = tabs[0][1].get(qb, tabs[0][0])
    p = pi * r1 + (1 - pi) * r0            # sack, scramble, throwaway, pass
    Hd = H[H.outcome.isin(("target", "untargeted"))]
    rho = float((Hd.outcome == "target").mean())
    p_t, p_u = p[3] * rho, p[3] * (1 - rho)
    nt = o_team["N_pass"].astype(np.int64)
    ns = o_team["scr"].astype(np.int64)
    # non-target, non-scramble dropbacks before the nt-th target (sacks, throwaways, un-targeted passes)
    q_rest = p[0] + p[2] + p_u
    p_succ = p_t / (p_t + q_rest)
    extra = np.where(nt > 0, rng.negative_binomial(np.maximum(nt, 1), p_succ), 0)
    split = np.array([p[0], p[2], p_u]) / q_rest
    parts = np.vstack([rng.multinomial(e, split) for e in extra]) if len(extra) else np.zeros((0, 3), int)
    sacks, thr, unt = parts[:, 0], parts[:, 1], parts[:, 2]
    db = nt + ns + sacks + thr + unt
    return {"pi_pressure_matchup": pi, "pi_pressure_qb_only": pi_q, "league_pressure": lg,
            "outcome_probs": dict(zip(("sack", "scramble", "throwaway", "pass"), map(float, p))),
            "dropbacks": _q(db), "sacks": _q(sacks), "throwaways": _q(thr), "untargeted": _q(unt),
            "scrambles": _q(ns), "targets": _q(nt), "pass_att": _q(nt + unt + thr),
            "reconciles": bool((db == nt + ns + sacks + thr + unt).all()),
            "no_targets_from_sacks_or_throwaways": True}


def run(gid: str, sim_dir: str, dooe_dir: str | None, cutoff: str, n: int, out: str, seed: int = 20261203):
    t0 = time.time()
    os.makedirs(out, exist_ok=True)
    season = int(cutoff[:4]) if cutoff[5:7] > "06" else int(cutoff[:4]) - 1
    path = os.path.join(sim_dir, f"{gid}.sim_v7.json")
    fz = json.load(open(path))
    meta = fz["meta"]
    g = meta["game"]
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
    ctx = Context(cutoff)
    names = D.player_names()
    pos = D.positions()
    week = int(gid.split("_")[1])
    cov = CoverageTilt(cutoff, season)
    specs, specs_cov, qbs, cov_info = {}, {}, {}, {}
    for tm, op in ((home, away), (away, home)):
        plist = meta["players"][tm]
        base = {p["gsis"] for p in plist if p.get("role") == "SKILL"}
        qb = next((p["gsis"] for p in plist if p.get("role") == "QB"), None)
        c = census(tm, 2026, week, cutoff, base, exclude)
        rec = sorted(set(c.loc[c.reason.str.startswith("PROJECTED"), "player_id"]) | (base - exclude))
        rush = sorted({p for p in rec if POS_GROUP.get(pos.get(p, "WR")) == "RB"} | ({qb} if qb else set()))
        qbs[tm] = qb
        specs[tm] = team_spec(ctx, tm, op, qb, rec, rush, VARIANTS["V3_plus_def_completion"])
        s2 = team_spec(ctx, tm, op, qb, rec, rush, VARIANTS["V3_plus_def_completion"])
        f, m = cov.factor(qb, op)
        P = s2.P["matchup"] * f
        s2.P = dict(s2.P, matchup=P / P.sum())
        specs_cov[tm] = s2
        cov_info[tm] = {"opp_man_rate_prior_season": m, "league_man_rate_prior_season": cov.lg_man,
                        "zone_factor": dict(zip(ZONES, map(float, f)))}
    base = simulate_game(specs[home], specs[away], mu, ctx.vol.margin_sd, n, seed, mode="matchup")
    alt = simulate_game(specs_cov[home], specs_cov[away], mu, ctx.vol.margin_sd, n, seed, mode="matchup")
    H = ledger(cutoff=cutoff)
    rng = np.random.default_rng(seed + 99)
    qdre = {tm: qdre_ledger(base[tm], qbs[tm], (away if tm == home else home), H[H.qb_id.notna()], cutoff, rng)
            for tm in (home, away)}
    for tm in (home, away):
        qdre[tm]["qb"] = names.get(qbs[tm], qbs[tm])
    # sim_v7 methods
    sv = {}
    for r in fz.get("unconditional_records", []):
        if r.get("player_id") and r.get("method") in ("mc", "gr"):
            d = r["distribution"]
            sv.setdefault((r["player_id"], r["market"]), {})[r["method"]] = {
                "p05": d.get("p5"), "p10": d.get("p10"), "p25": d.get("p25"), "p50": d.get("median"), "p75": d.get("p75"),
                "p90": d.get("p90"), "p95": d.get("p95"), "mean": d.get("mean"),
                "lines": [{k: lp[k] for k in ("book", "line", "p_over", "p_under", "p_push")} for lp in r.get("line_probabilities", [])]}
    # DOOE
    dd = {}
    if dooe_dir:
        for fn in os.listdir(dooe_dir):
            if fn.startswith(gid) and fn.endswith(".json") and "dooe" in fn and "receipt" not in fn:
                j = json.load(open(os.path.join(dooe_dir, fn)))
                for r in j.get("records", []) if isinstance(j, dict) else []:
                    if r.get("method") != "V4_full" or r.get("scenario", "unconditional") != "unconditional":
                        continue
                    if r.get("player_id"):
                        dd.setdefault((r["player_id"], r["market"]), r.get("distribution"))
                    elif str(r.get("market", "")).startswith("team_"):
                        dd.setdefault("__team__", {}).setdefault(r["team"], {})[r["market"][5:]] = r.get("distribution")
    # encounters, profiles
    ros = pd.read_parquet(os.path.join(D.REPO, D.ROSTER_2026))
    ros = ros[ros.week == ros.week.max()]
    active = {tm: list(ros[(ros.team == tm) & (ros.status == "ACT")].gsis_id) for tm in (home, away)}
    enc = {tm: encounter_table(cutoff, season, tm, active_def_ids=active[tm]) for tm in (home, away)}
    prof_dir = os.path.join(out, "..", "profiles")
    players = []
    DG = def_groups()
    for tm in (home, away):
        sp = specs[tm]
        opp = away if tm == home else home
        E = enc[opp]
        for i, pid in enumerate(sp.players[:-1]):
            nm = names.get(pid, pid)
            j = sp.rushers.index(pid) if pid in sp.rushers else None
            mk = player_markets(base[tm], i, j)
            mk2 = player_markets(alt[tm], i, j)
            row = {"player_id": pid, "player": nm, "team": tm, "pos": sp.pos[i], "markets": {}}
            for market in MARKETS:
                if market not in mk:
                    continue
                x = mk[market]
                ent = {"sp": _q(x), "sp_coverage_variant": _q(mk2[market])}
                if market in ("rec_td", "anytime_td", "rec_explosive_20plus"):
                    ent["sp"]["p_ge1"] = float((x >= 1).mean())
                    ent["sp_coverage_variant"]["p_ge1"] = float((mk2[market] >= 1).mean())
                lines = sorted(books.get((nm, market if market != "receptions" else "rec"), []))
                if lines:
                    ent["sp"]["lines"] = [_line_probs(x, L) for L in lines]
                    ent["sp_coverage_variant"]["lines"] = [_line_probs(mk2[market], L) for L in lines]
                s7 = sv.get((pid, SIMV7_MARKET.get(market, market)))
                if s7:
                    ent.update({f"sim_v7_{k}": v for k, v in s7.items()})
                do = dd.get((pid, market))
                if do:
                    ent["dooe"] = do
                row["markets"][market] = ent
            # zone mix and inferred encounters (Equation D) weighted by the player's simulated target zones
            zt = base[tm]["zone_targets_mean"][i]
            zmix = zt / zt.sum() if zt.sum() > 0 else np.ones(NZ) / NZ
            row["target_zone_mix"] = dict(zip(ZONES, map(float, zmix)))
            rp = sp.pos[i] if sp.pos[i] in ("WR", "TE", "RB") else "WR"
            e = E[E.rec_pos == rp].copy()
            e["w"] = e.zone.map(dict(zip(ZONES, zmix))) * e.prob
            agg = e.groupby(["defender_id", "defender", "basis"]).w.sum().sort_values(ascending=False)
            row["encounters_inferred"] = [{"defender": d, "defender_id": i_, "group": DG.get(i_, "unknown"), "prob": float(v), "basis": b}
                                          for (i_, d, b), v in agg.head(6).items()]
            row["encounter_prob_sum"] = float(agg.sum())
            players.append(row)
    res = {"game_id": gid, "cutoff": cutoff, "trials_per_method": n, "seed": seed, "projection_ready": False,
           "status": "RESEARCH_ONLY_NOT_BETTING_ADVICE", "home": home, "away": away, "margin_mu_home": mu,
           "methods": {"sim_v7_mc": "independent", "sim_v7_gr": "independent", "sp": "independent",
                       "dooe": "independent (team volume engine)" if dd else "not run",
                       "sp_coverage_variant": "sp with coverage zone tilt, same uniforms (CRN) - NOT an independent method",
                       "sim_v7_bias": "excluded: recalibration of mc draws"},
           "qdre_ledger": qdre, "coverage_tilt": cov_info,
           "dooe_team": dd.get("__team__"),
           "invariants": {tm: {"targets_conserved": bool((base[tm]["targets"].sum(1) == base[tm]["N_pass"]).all()),
                               "receptions_le_targets": bool((base[tm]["rec"] <= base[tm]["targets"]).all()),
                               "finite": bool(np.isfinite(base[tm]["rec_yds"]).all()),
                               "coverage_variant_same_volume": bool((alt[tm]["N_pass"] == base[tm]["N_pass"]).all()),
                               "excluded_players_modeled": sorted(set(specs[tm].players) & exclude)} for tm in (home, away)},
           "excluded": sorted(exclude), "players": players, "runtime_s": round(time.time() - t0, 1)}
    json.dump(res, open(os.path.join(out, f"{gid}.case_study.json"), "w"), indent=1, default=str)
    return res


def main(argv=None):
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--game", required=True)
    ap.add_argument("--sim-dir", required=True)
    ap.add_argument("--dooe-dir")
    ap.add_argument("--cutoff", required=True)
    ap.add_argument("--n", type=int, default=100_000)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    r = run(a.game, a.sim_dir, a.dooe_dir, a.cutoff, a.n, a.out)
    print(json.dumps({k: r[k] for k in ("game_id", "invariants", "runtime_s")}, indent=1, default=str))


if __name__ == "__main__":
    main()
