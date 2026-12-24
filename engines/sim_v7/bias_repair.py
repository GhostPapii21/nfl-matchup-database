"""SIM V7 Bias engine repair: exact-engine chronological replay, joint-mechanism refit and acceptance.

Why this exists
---------------
`calibration_v7.json` was fitted on engine `sim_v7.0.0` with marginal per-market PIT maps and scored at a
historical-median *proxy* line. The live engine is `sim_v7.3.x` and the live Bias method is a *joint* whole-row
reweight anchored on each QB's passing-yard PIT (`engine.joint_bias_reweight`). The legacy fit therefore tests
neither the engine nor the mechanism that runs. This module:

1. `replay`   re-simulates every historical game with the CURRENT engine (version + source hash recorded),
              using only games that had FINISHED before kickoff (kickoff + 4.5 h), official gameday inactives
              excluded (nflverse weekly roster status != ACT, the pregame inactive list), and the reported
              closing spread/total (a pregame number). Raw joint MC draws are stored per game (npz) with an
              opportunity-integrity receipt; nothing is scored at replay time.
2. `evaluate` fits the passing-yard anchor map walk-forward (map for week W uses only rows whose game finished
              before week W began), selects K and anchor weight on the validation block only, then scores the
              untouched test block for: raw MC, the legacy map as production uses it today (v7.0 map, weight
              0.20), and the repaired map, all through the real `joint_bias_reweight`. Scores: exact sample
              CRPS, MAE / signed error of the median, 50/80% coverage, PIT reliability, by market, position,
              production category and game environment; Brier only at VERIFIED pregame sportsbook lines.

Distribution calibration (vs actual football outcomes) and threshold-probability calibration (needs verified
historical prices) are reported separately. The market component is never certified from proxy lines.

Usage
  python -m engines.sim_v7.bias_repair replay --seasons 2024:4-18 2025:4-18 2026:3-14 --out runs/bias_repair --procs 3
  python -m engines.sim_v7.bias_repair evaluate --dir runs/bias_repair --out research/bias_repair_2026-12-21
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone

import numpy as np
import pandas as pd

from engines import input_manifest as IM
from engines.asof import kickoff_utc
from . import data as D
from . import engine as E
from . import calibration_gate as CG

# ------------------------------------------------------------------------------------------------ constants
REPLAY_FEATURES = ("schedule_close_implied_totals", "last8_team_context", "official_gameday_inactives_excluded",
                   "completed_games_only_cutoff", "rush_fill_reserve", "joint_bias_coupling",
                   "true_dropback_layer", "decoupled_scoring", "opportunity_v6",
                   "share_efficiency_gauges")
GAME_LENGTH = timedelta(hours=4, minutes=30)  # a prior game counts as known only once it has surely finished
# Splits fixed BEFORE any repaired-engine outcome was scored (2026-12-21). Week 14 2026 informed earlier model
# work and Week 15 is the live week, so both are diagnostic only.
SPLITS = {
    "fit": [(2024, range(4, 19)), (2025, range(4, 19))],
    "validation": [(2026, range(3, 9))],
    "test": [(2026, range(9, 14))],
    "diagnostic": [(2026, range(14, 16))],
    # Late-season challenger (added after the pre-registered result; see README for what was seen first)
    "late_validation": [(2025, range(9, 19))],
}
LATE_WEEK = 9
# The 2026 replay reads the registered current-week inputs (engines/current_inputs.json), the same files the live
# engine reads, instead of a fixed Week 14 play-by-play and a Dec 21 roster that stopped at Week 15.
PBP_2026_REPLAY = IM.registered("pbp_2026")
ROSTERS = {
    2024: "data/historical/nflverse/raw_rosters_weekly/roster_weekly_2024_pulled_20261221T1145Z.parquet",
    2025: "data/historical/nflverse/raw_rosters_weekly/roster_weekly_2025_pulled_20261221T1145Z.parquet",
    2026: IM.registered("roster_2026"),
}
LEGACY_WEIGHT = 0.20
KS = (25, 100, 400, 1600)
WEIGHTS = (0.0, 0.25, 0.5, 0.75, 1.0)  # 0.0 = identity (no reweight) must be selectable
GRID = np.linspace(0, 1, 101)
COUNT_STATS = ("att", "cmp", "tgt", "rec", "car", "passtd", "rushtd", "rectd")
CATEGORY = {"pass_att": "volume", "pass_cmp": "volume", "rush_att": "volume", "targets": "volume",
            "receptions": "volume", "pass_yds": "yards", "rush_yds": "yards", "rec_yds": "yards",
            "rush_rec_yds": "yards", "pass_td": "td", "rush_td": "td", "rec_td": "td", "team_points": "team"}
MIN_TEST_OBS = 100            # per market, independent player-games
MIN_TEST_GAMES_ANCHOR = 40    # pass_yds anchor: distinct games in the test block


def engine_source_hash() -> str:
    h = hashlib.sha256()
    here = os.path.dirname(__file__)
    for f in ("engine.py", "data.py", "opportunity.py", "opportunity_window.py"):
        p = os.path.join(here, f)
        if os.path.exists(p):
            h.update(open(p, "rb").read())
    return h.hexdigest()


def feature_signature_hash(features=REPLAY_FEATURES) -> str:
    return hashlib.sha256("|".join(sorted(features)).encode()).hexdigest()[:16]


# ------------------------------------------------------------------------------------------------ integrity
def opportunity_integrity(X: dict, ctxs: dict, excluded: set | None = None) -> dict:
    """Fail-closed checks on one joint draw set. Every rule is evaluated on the same row index, so a violation
    means an impossible simulated game, not a marginal inconsistency."""
    fails = []
    if not X:
        return {"status": "REFUSED", "failures": [{"rule": "empty_draws"}], "checked": 0}
    lens = {len(v) for v in X.values()}
    if len(lens) != 1 or 0 in lens:
        return {"status": "REFUSED", "failures": [{"rule": "ragged_or_empty_arrays", "lengths": sorted(lens)}],
                "checked": 0}
    n = lens.pop()
    for k, v in X.items():
        a = np.asarray(v, dtype=float)
        if not np.isfinite(a).all():
            fails.append({"rule": "non_finite", "key": k, "violations": int((~np.isfinite(a)).sum())})
        stat = k.split("|")[-1]
        if stat in COUNT_STATS or stat in ("pts", "q1", "q2", "q3", "q4", "team_dropbacks", "team_targets",
                                           "team_scrambles", "team_designed", "team_skill_designed"):
            bad = int(((a < 0) | (np.abs(a - np.round(a)) > 1e-6)).sum())
            if bad:
                fails.append({"rule": "negative_or_fractional_count", "key": k, "violations": bad})
    for ctx in ctxs.values():
        t = ctx.team
        tgt_sum = np.zeros(n)
        car_sum = np.zeros(n)
        for gs, role in zip(ctx.players.gsis, ctx.players.role):
            gs = str(gs)
            if excluded and gs in excluded:
                fails.append({"rule": "inactive_player_simulated", "player_id": gs})
            for left, right in (("rec", "tgt"), ("cmp", "att"), ("rectd", "rec"), ("passtd", "cmp"), ("rushtd", "car")):
                a, b = X.get(f"{gs}|{left}"), X.get(f"{gs}|{right}")
                if a is not None and b is not None:
                    bad = int((np.asarray(a) > np.asarray(b)).sum())
                    if bad:
                        fails.append({"rule": f"{left}_exceeds_{right}", "player_id": gs, "violations": bad})
            if f"{gs}|tgt" in X:
                tgt_sum += X[f"{gs}|tgt"]
            if f"{gs}|car" in X and role != "QB":
                car_sum += X[f"{gs}|car"]
            ry, cy = X.get(f"{gs}|rushyds"), X.get(f"{gs}|recyds")
            if ry is not None and cy is not None:
                combo = np.asarray(ry, dtype=float) + np.asarray(cy, dtype=float)
                if not np.isfinite(combo).all():
                    fails.append({"rule": "combined_yards_non_finite", "player_id": gs})
        if f"{t}|team_targets" in X:
            bad = int((tgt_sum > X[f"{t}|team_targets"] + 1e-6).sum())
            if bad:
                fails.append({"rule": "player_targets_exceed_team_targets", "team": t, "violations": bad})
        if f"{t}|team_skill_designed" in X:
            bad = int((car_sum > X[f"{t}|team_skill_designed"] + 1e-6).sum())
            if bad:
                fails.append({"rule": "skill_carries_exceed_team_designed", "team": t, "violations": bad})
        if f"{t}|pts" in X and f"{t}|q1" in X:
            qs = sum(np.asarray(X[f"{t}|q{q}"], dtype=float) for q in (1, 2, 3, 4))
            bad = int((np.abs(qs - X[f"{t}|pts"]) > 1e-6).sum())
            if bad:
                fails.append({"rule": "quarters_do_not_sum_to_points", "team": t, "violations": bad})
    return {"status": "PASS" if not fails else "REFUSED", "failures": fails[:50], "n_failures": len(fails),
            "checked": n}


# ------------------------------------------------------------------------------------------------ replay
def _schedule() -> pd.DataFrame:
    s = pd.read_csv(os.path.join(D.REPO, D.GAMES_FILE))
    latest = sorted(glob.glob(os.path.join(D.REPO, "data/historical/nflverse/games_2026_pulled_*.csv")))
    if latest:
        s26 = pd.read_csv(latest[-1])
        s = pd.concat([s[s.season != 2026], s26[s26.season == 2026]], ignore_index=True)
    return s


def _inactives(season: int, week: int) -> dict:
    r = pd.read_parquet(os.path.join(D.REPO, ROSTERS[season]), columns=["team", "week", "status", "gsis_id", "game_type"])
    r = r[(r.week == week) & r.gsis_id.notna()]
    out = {}
    for team, g in r.groupby("team"):
        out[D.NV.get(team, team)] = {"inactive": set(g[g.status != "ACT"].gsis_id.astype(str)),
                                     "active": set(g[g.status == "ACT"].gsis_id.astype(str))}
    return out


def _team_history_ids(P, home, away, gameday) -> dict:
    """Every player who touched the ball for each team before gameday (candidates for its context window)."""
    out = {}
    for t in (home, away):
        g = P[(P.posteam == t) & (P.game_date < gameday)]
        ids = set()
        for c in ("passer_player_id", "receiver_player_id", "rusher_player_id"):
            ids |= set(g[c].dropna().astype(str))
        out[t] = ids
    return out


def completed_before(catalog, gameday, gametime) -> tuple[list, bool]:
    kick = kickoff_utc(gameday, gametime)
    if kick is None:
        return [gid for gid, d, _ in catalog if str(d) < str(gameday)], False
    kept = []
    for gid, d, c in catalog:
        k = kickoff_utc(d, c)
        if k is not None and k + GAME_LENGTH <= kick:
            kept.append(gid)
    return kept, True


def replay_week(season: int, week: int, outdir: str, n: int = 2000, seed: int = 20261221, log=print) -> list:
    D.use_pbp_2026(PBP_2026_REPLAY)
    P = D.load_pbp()
    sched = _schedule()
    catalog = list(zip(sched.game_id.astype(str), sched.gameday.astype(str), sched.gametime))
    locks = D.lock_game_ids()
    try:
        ina = _inactives(season, week)
    except Exception as ex:  # roster source missing: fail closed for the week
        log(f"{season} wk{week}: NO_INACTIVE_SOURCE {ex}")
        return []
    wk = P[(P.season == season) & (P.week == week)]
    receipts = []
    for gid in sorted(wk.game_id.unique()):
        path = os.path.join(outdir, f"{gid}.npz")
        if os.path.exists(path) and os.path.exists(path.replace(".npz", ".json")):
            receipts.append(json.load(open(path.replace(".npz", ".json"))))
            continue
        row = sched[sched.game_id == gid]
        if row.empty:
            continue
        row = row.iloc[0]
        home, away = D.NV.get(row.home_team, row.home_team), D.NV.get(row.away_team, row.away_team)
        ids, ok = completed_before(catalog, row.gameday, row.gametime)
        sl, tl = row.get("spread_line"), row.get("total_line")
        imp = None if (pd.isna(sl) or pd.isna(tl)) else {home: (tl + sl) / 2, away: (tl - sl) / 2}
        # Per-team exclusion: a modelled player must be ACTIVE on THIS team's gameday roster. Inactives alone were
        # not enough: players who changed teams (offseason, trades) stayed in their old team's history window and
        # were simulated for it, which the integrity gate caught as player targets > team targets.
        hist = _team_history_ids(P, home, away, str(row.gameday))
        excl_by = {t: (hist[t] - (ina.get(t) or {}).get("active", set())) | (ina.get(t) or {}).get("inactive", set())
                   for t in (home, away)}
        excl = excl_by[home] | excl_by[away]
        rec = dict(game_id=gid, season=season, week=week, home=home, away=away, gameday=str(row.gameday),
                   gametime=str(row.gametime), leakage_free=ok, implied=imp, lock_game=gid in locks,
                   engine=E.ENGINE_VERSION, engine_source_sha256=engine_source_hash(),
                   feature_signature=list(REPLAY_FEATURES), n=n, seed=E.seed_for(seed, gid, "mc"),
                   n_inactive_excluded=len(excl), roster_rule="active_on_team_gameday_roster")
        try:
            ctxs = {t: D.team_context(t, str(row.gameday), exclude=excl_by[t], before_game_ids=frozenset(ids))
                    for t in (home, away)}
        except Exception as ex:
            rec.update(status="SKIPPED_CONTEXT", reason=str(ex))
            json.dump(rec, open(path.replace(".npz", ".json"), "w"), default=str)
            receipts.append(rec)
            continue
        plans = {t: E.mc_team_plan(ctxs[t], ctxs[[x for x in ctxs if x != t][0]], (imp or {}).get(t)) for t in ctxs}
        X = E.mc_batch(ctxs, plans, n, np.random.default_rng(rec["seed"]))
        integ = opportunity_integrity(X, ctxs, None)
        for t in (home, away):  # nobody simulated for a team unless active on its roster
            stray = set(map(str, ctxs[t].players.gsis)) & excl_by[t]
            if stray:
                integ["status"] = "REFUSED"
                integ.setdefault("failures", []).append({"rule": "player_not_active_for_team", "team": t,
                                                         "players": sorted(stray)})
        act = D.actual_player_stats(gid)
        ag = D.actual_game(gid)
        players = []
        for t in (home, away):
            for gs, nm, role, pos in zip(ctxs[t].players.gsis, ctxs[t].players.name, ctxs[t].players.role,
                                         ctxs[t].players.pos):
                players.append(dict(team=t, player_id=str(gs), name=nm, role=role, pos=pos,
                                    settled=bool(gs in act.index),
                                    actual={s: float(act.loc[gs, s]) for s in D.STATS} if gs in act.index else None))
        rec.update(status="OK" if integ["status"] == "PASS" else "REFUSED_INTEGRITY", integrity=integ,
                   players=players, actual_pts={home: ag["home_pts"], away: ag["away_pts"]},
                   qbs={t: str(ctxs[t].players[ctxs[t].players.role == "QB"].gsis.iloc[0])
                        if (ctxs[t].players.role == "QB").any() else None for t in ctxs},
                   pbp_source=D.PBP_FILES.get(season))
        np.savez_compressed(path, **{k: np.asarray(v, dtype=np.float32) for k, v in X.items()})
        json.dump(rec, open(path.replace(".npz", ".json"), "w"), default=str)
        receipts.append(rec)
    log(f"{season} wk{week}: {len(receipts)} games")
    return receipts


def _replay_job(args):
    season, week, outdir, n = args
    return replay_week(season, week, outdir, n=n, log=lambda m: print(m, flush=True))


# ------------------------------------------------------------------------------------------------ scoring
def crps_sample(x: np.ndarray, a: float) -> float:
    """Exact CRPS of the empirical distribution: E|X-a| - 0.5 E|X-X'| (sorted O(n log n) form)."""
    xs = np.sort(np.asarray(x, dtype=float))
    n = len(xs)
    i = np.arange(1, n + 1)
    return float(np.mean(np.abs(xs - a)) - np.sum((2 * i - n - 1) * xs) / (n * n))


def pit_value(x: np.ndarray, a: float, rng) -> float:
    lo, eq = float((x < a).mean()), float((x == a).mean())
    return lo + rng.random() * eq


def fit_anchor_map(pits: np.ndarray, K: float) -> np.ndarray:
    if len(pits) == 0:
        return GRID.copy()
    lam = len(pits) / (len(pits) + K)
    g = np.clip(lam * np.quantile(pits, GRID) + (1 - lam) * GRID, 0, 1)
    return np.maximum.accumulate(g)


def _ctx_stub(rec):
    """Minimal ctx objects for joint_bias_reweight: it only reads ctx.players (role, gsis)."""
    class C:  # noqa: D401
        pass
    out = {}
    for t in (rec["home"], rec["away"]):
        c = C()
        c.team = t
        pl = [p for p in rec["players"] if p["team"] == t]
        c.players = pd.DataFrame({"gsis": [p["player_id"] for p in pl], "role": [p["role"] for p in pl],
                                  "name": [p["name"] for p in pl], "pos": [p["pos"] for p in pl]})
        out[t] = c
    return out


def market_rows(rec: dict, X: dict) -> list:
    """(key, market, position, actual, draws) for every settled player-market + team points."""
    rows = []
    for p in rec["players"]:
        if not p["settled"]:
            continue
        stats = E.QB_STATS if p["role"] == "QB" else E.SK_STATS
        for s in stats:
            k = f"{p['player_id']}|{s}"
            if k in X:
                rows.append((k, E.MARKET[s], p["pos"], p["actual"][s], X[k]))
        if p["role"] != "QB":
            ry, cy = X.get(f"{p['player_id']}|rushyds"), X.get(f"{p['player_id']}|recyds")
            if ry is not None and cy is not None:
                rows.append((f"{p['player_id']}|rush_rec_yds", "rush_rec_yds", p["pos"],
                             p["actual"]["rushyds"] + p["actual"]["recyds"], ry + cy))
    for t in (rec["home"], rec["away"]):
        rows.append((f"{t}|pts", "team_points", "TEAM", float(rec["actual_pts"][t]), X[f"{t}|pts"]))
    return rows


def relevant(market: str, draws: np.ndarray) -> bool:
    """Structural-zero filter using the forecast only (never the outcome): P90 of the forecast > 0."""
    return market == "team_points" or float(np.quantile(draws, 0.9)) > 0


def score(draws: np.ndarray, a: float, rng) -> dict:
    q = np.quantile(draws, (0.1, 0.25, 0.5, 0.75, 0.9))
    return dict(crps=crps_sample(draws, a), ae=abs(q[2] - a), err_median=q[2] - a, err_mean=float(draws.mean()) - a,
                in50=float(q[1] <= a <= q[3]), in80=float(q[0] <= a <= q[4]), pit=pit_value(draws, a, rng))


def _env(rec):
    imp = rec.get("implied") or {}
    tot = sum(imp.values()) if imp else None
    return ("no_line" if tot is None else "low_total(<41)" if tot < 41 else "high_total(>=48)" if tot >= 48
            else "mid_total(41-47.5)")


def _in(split, season, week):
    return any(season == s and week in w for s, w in SPLITS[split])


def load_runs(d: str, engine: str | None = None, allow_refused_integrity: bool = False) -> list:
    """Replay receipts usable for scoring. engine=None means the running engine version; '*' accepts any single
    version found in the directory (challenger comparisons)."""
    recs = []
    for jp in sorted(glob.glob(os.path.join(d, "*.json"))):
        r = json.load(open(jp))
        ok = r.get("status") == "OK" or (allow_refused_integrity and r.get("status") == "REFUSED_INTEGRITY")
        if not ok or r.get("lock_game") or not r.get("leakage_free"):
            continue
        if engine != "*" and r.get("engine") != (engine or E.ENGINE_VERSION):
            continue
        r["_npz"] = jp.replace(".json", ".npz")
        r["_kick"] = kickoff_utc(r["gameday"], r["gametime"])
        recs.append(r)
    return sorted(recs, key=lambda r: (r["_kick"], r["game_id"]))


def anchor_pits(recs: list, seed: int = 11) -> pd.DataFrame:
    """Raw-MC passing-yard PIT for every settled starting QB (the anchor the joint reweight uses)."""
    rng = np.random.default_rng(seed)
    rows = []
    for r in recs:
        X = np.load(r["_npz"])
        for t, qb in (r.get("qbs") or {}).items():
            p = next((p for p in r["players"] if p["player_id"] == qb), None)
            if not qb or p is None or not p["settled"] or f"{qb}|passyds" not in X:
                continue
            rows.append(dict(game_id=r["game_id"], season=r["season"], week=r["week"], kick=r["_kick"], team=t,
                             qb=qb, pit=pit_value(X[f"{qb}|passyds"], p["actual"]["passyds"], rng)))
    return pd.DataFrame(rows)


def walk_forward_maps(recs: list, pits: pd.DataFrame, K: float, min_week: int | None = None) -> dict:
    """Map for each (season, week): fitted on anchor PITs of games that FINISHED before that week's first kick.
    min_week (late-season challenger): only PITs from weeks >= min_week of any season are used."""
    if min_week is not None:
        pits = pits[pits.week >= min_week]
    maps = {}
    for (s, w), grp in pd.DataFrame([dict(season=r["season"], week=r["week"], kick=r["_kick"]) for r in recs]
                                    ).groupby(["season", "week"]):
        first = grp.kick.min()
        tr = pits[pits.kick + GAME_LENGTH <= first]
        maps[(s, w)] = (fit_anchor_map(tr.pit.values, K), len(tr))
    return maps


def evaluate_block(recs: list, split: str, variants: dict, seed: int = 5) -> pd.DataFrame:
    """variants: name -> callable(rec) -> (calib dict or None, weight, eligible flag)."""
    out = []
    for r in recs:
        if not _in(split, r["season"], r["week"]):
            continue
        Xr = {k: v.astype(float) for k, v in np.load(r["_npz"]).items()}
        ctxs = _ctx_stub(r)
        for vname, fn in variants.items():
            calib, weight = fn(r)
            if calib is None:
                X = Xr
            else:
                rng = np.random.default_rng(E.seed_for(seed, r["game_id"], "joint_recal"))
                X, _aud = joint_bias_reweight_weighted(Xr, ctxs, calib, rng, weight) if weight > 0 else (Xr, None)
            srng = np.random.default_rng(E.seed_for(seed, r["game_id"], "score"))
            for key, mk, pos, a, draws in market_rows(r, X):
                if not relevant(mk, market_rows_raw(Xr, key)):
                    continue
                d = score(np.asarray(draws, dtype=float), a, srng)
                out.append(dict(variant=vname, game_id=r["game_id"], season=r["season"], week=r["week"], key=key,
                                market=mk, pos=pos, category=CATEGORY.get(mk, "other"), env=_env(r), actual=a, **d))
    return pd.DataFrame(out)


def market_rows_raw(Xr, key):
    if key.endswith("|rush_rec_yds"):
        pid = key.split("|")[0]
        return Xr[f"{pid}|rushyds"] + Xr[f"{pid}|recyds"]
    return Xr[key]


def joint_bias_reweight_weighted(X, ctxs, calib, rng, weight):
    """Call the production joint reweight with an explicit map weight (production: 1.0 if eligible else 0.2)."""
    old = E.ENGINE_VERSION
    c = dict(calib)
    if weight >= 1.0:
        c["engine"] = old
        return E.joint_bias_reweight(X, ctxs, c, rng, calibrated_eligible=True)
    c["engine"] = "__weighted__"
    return E.joint_bias_reweight(X, ctxs, c, rng, legacy_weight=weight, calibrated_eligible=False)


def summarize(df: pd.DataFrame, by=("variant", "market")) -> pd.DataFrame:
    g = df.groupby(list(by))
    s = g.agg(n=("crps", "size"), games=("game_id", "nunique"), crps=("crps", "mean"), mae=("ae", "mean"),
              median_err=("err_median", "mean"), mean_err=("err_mean", "mean"), cov50=("in50", "mean"),
              cov80=("in80", "mean"))
    return s.round(4).reset_index()


def paired_delta(df: pd.DataFrame, a: str, b: str, by="market", n_boot: int = 2000, seed: int = 3) -> pd.DataFrame:
    """CRPS(b) - CRPS(a) per market with a game-clustered bootstrap 95% interval (negative = b better)."""
    rng = np.random.default_rng(seed)
    A = df[df.variant == a][["game_id", "key", by, "crps"]].rename(columns={"crps": "a"})
    Bv = df[df.variant == b][["game_id", "key", "crps"]].rename(columns={"crps": "b"})
    j = A.merge(Bv, on=["game_id", "key"]).rename(columns={by: "market"})
    rows = []
    for mk, g in list(j.groupby("market")) + [("ALL", j)]:
        per_game = g.assign(d=g.b - g.a).groupby("game_id").d.agg(["sum", "size"])
        gids = per_game.index.values
        boots = []
        for _ in range(n_boot):
            pick = rng.choice(len(gids), len(gids))
            sub = per_game.iloc[pick]
            boots.append(sub["sum"].sum() / sub["size"].sum())
        rows.append(dict(market=mk, n=int(len(g)), games=int(len(gids)), delta=round(float((g.b - g.a).mean()), 4),
                         lo=round(float(np.percentile(boots, 2.5)), 4), hi=round(float(np.percentile(boots, 97.5)), 4)))
    return pd.DataFrame(rows)


def reliability(df: pd.DataFrame, variant: str) -> dict:
    """PIT histogram deciles per market (uniform = 0.10 each) and the max deviation."""
    out = {}
    for mk, g in df[df.variant == variant].groupby("market"):
        h = np.histogram(g.pit, bins=10, range=(0, 1))[0] / max(len(g), 1)
        out[mk] = dict(n=int(len(g)), deciles=[round(float(x), 3) for x in h],
                       max_dev=round(float(np.abs(h - 0.1).max()), 3))
    return out


# ------------------------------------------------------------------------------------------------ verified lines
def verified_lines() -> pd.DataFrame:
    """Two-sided pregame player lines with capture time before kickoff, from the canonical Ghost6 archive.
    Returns columns game_id, player_id, market, line, captured_utc, book. Empty when unavailable."""
    p = os.path.join(D.REPO, "data/historical/odds_canonical/ghost6_inventory/canonical/CANONICAL_PREGAME_GHOST6.csv.gz")
    if not os.path.exists(p):
        return pd.DataFrame()
    return pd.read_csv(p, low_memory=False)


# ------------------------------------------------------------------------------------------------ CLI
def _parse_seasons(specs):
    jobs = []
    for s in specs:
        season, wk = s.split(":")
        lo, hi = map(int, wk.split("-"))
        jobs += [(int(season), w) for w in range(lo, hi + 1)]
    return jobs


def main(argv=None):
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    r = sp.add_parser("replay")
    r.add_argument("--seasons", nargs="+", required=True)
    r.add_argument("--out", required=True)
    r.add_argument("--n", type=int, default=2000)
    r.add_argument("--procs", type=int, default=1)
    c = sp.add_parser("compare")
    c.add_argument("--champion", required=True)
    c.add_argument("--challenger", required=True)
    c.add_argument("--out", required=True)
    c.add_argument("--champion-allow-refused", action="store_true",
                   help="score a champion whose draws fail integrity (e.g. the pre-fix TD allocation)")
    e = sp.add_parser("evaluate")
    e.add_argument("--dir", required=True)
    e.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "replay":
        os.makedirs(a.out, exist_ok=True)
        jobs = [(s, w, a.out, a.n) for s, w in _parse_seasons(a.seasons)]
        t0 = time.time()
        if a.procs > 1:
            from multiprocessing import Pool
            with Pool(a.procs) as pool:
                list(pool.imap_unordered(_replay_job, jobs))
        else:
            for j in jobs:
                _replay_job(j)
        print(f"replay done in {time.time()-t0:.0f}s")
        return 0
    if a.cmd == "compare":
        from .bias_repair_eval import run_compare
        return run_compare(a.champion, a.challenger, a.out, champion_allow_refused=a.champion_allow_refused)
    from .bias_repair_eval import run_evaluation
    return run_evaluation(a.dir, a.out)


if __name__ == "__main__":
    sys.exit(main())
