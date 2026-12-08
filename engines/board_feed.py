"""Board feed: the three research engines (sim_v7, spatial, DOOE) reduced to one compact file per game for the dashboard.

    # run all three engines for a game (or several) and write the feed
    python -m engines.board_feed run --games 2026_13_X_Y ... --cutoff 2026-12-03 --n 100000 --work runs/board_feed_2026-12-03
    # or build the feed from engine outputs that already exist
    python -m engines.board_feed build --sim-v7 <dir> --sp <dir> --dooe <dir> [--games ...] [--out dashboard/engine_feed]

The dashboard (dashboard/engine_board.py) reads dashboard/engine_feed/<game_id>.json when it exists and shows it next to
the usage board. Nothing here sets projection_ready: every feed is research only.

Per player and market (targets, receptions, rec_yds, rush_att, rush_yds) the feed keeps each engine's median and 10th/90th
percentile, and a blended median (mean of the engines that priced him). The ceiling flag ("strong lean") is rule v2:

  receiving  P(rec yds >= 90)  = mean of sim_v7 mc and spatial (matchup mode)   flagged at >= 0.12
  rushing    P(rush yds >= 100) = sim_v7 mc                                     flagged at >= 0.18
  "strong" tier at twice the cut.

Cuts were chosen on 2025 weeks 10-18 (smallest cut whose hit rate is at least 4x the base rate) and checked on 2026 weeks
4-12, which never informed them. Backtest and numbers: research/mnf_grade_2026-12-01/.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from datetime import datetime, timezone
from hashlib import sha256

from personnel.ledger import PersonnelError
from personnel.scenario_adapter import verified_frozen_personnel

MARKETS = ("targets", "receptions", "rec_yds", "rush_att", "rush_yds")
CEILING_V2 = {
    "rec_yds": {"threshold": 90, "cut": 0.12, "engines": ["sim_v7_mc", "spatial"]},
    "rush_yds": {"threshold": 100, "cut": 0.18, "engines": ["sim_v7_mc"]},
    "strong_multiple": 2.0,
    "chosen_on": "2025 wk10-18 walk-forward (smallest cut with hit rate >= 4x base rate)",
    "checked_on": "2026 wk4-12 walk-forward (never used to choose)",
}
# 2026 wk4-12 walk-forward results of rule v2 vs the old spatial-only receiving rule (research/mnf_grade_2026-12-01/)
CEILING_RECORD = {
    "rec_yds": {"flags_per_week": 27.6, "hit_rate": 0.31, "base_rate": 0.065, "caught_share": 0.675,
                "old_rule_caught_share": 0.351, "old_rule_hit_rate": 0.323},
    "rush_yds": {"flags_per_week": 8.1, "hit_rate": 0.356, "base_rate": 0.071, "caught_share": 0.491,
                 "old_rule_caught_share": 0.0, "old_rule_hit_rate": None},
}
QKEYS = (("p05", .05), ("p5", .05), ("p10", .10), ("p15", .15), ("p20", .20), ("p25", .25), ("p50", .50), ("median", .50),
         ("p75", .75), ("p90", .90), ("p95", .95))


def _norm(name: str | None) -> str:
    return (name or "").replace(" Jr.", "").replace(" Sr.", "").replace(" III", "").replace(" II", "").strip().lower()


def _r(x, nd=1):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else round(float(x), nd)


def p_ge(dist: dict, t: float, explicit: dict | None = None) -> float | None:
    """P(stat >= t). Uses explicit threshold probabilities when the engine priced nearby thresholds (log-linear between
    them), otherwise the quantiles (linear inside p05-p95, an exponential tail beyond p95 fitted to p90-p95)."""
    if explicit:
        pts = sorted((float(k), float(v)) for k, v in explicit.items())
        ks = [k for k, _ in pts]
        if ks[0] <= t <= ks[-1]:
            for (k0, v0), (k1, v1) in zip(pts, pts[1:]):
                if k0 <= t <= k1:
                    if k1 == k0:
                        return v0
                    w = (t - k0) / (k1 - k0)
                    return float(math.exp((1 - w) * math.log(max(v0, 1e-6)) + w * math.log(max(v1, 1e-6))))
    q = {}
    for k, u in QKEYS:
        if k in dist and dist[k] is not None:
            q[u] = float(dist[k])
    if len(q) < 3:
        return None
    us = sorted(q)
    vs = [q[u] for u in us]
    if t <= vs[0]:
        return 1 - us[0] if t > 0 else 1.0
    if t > vs[-1]:
        lo, hi = q.get(.90), q.get(.95)
        if lo is None or hi is None or hi <= lo:
            return 0.0
        return float(0.05 * math.exp(-(t - hi) * math.log(2) / (hi - lo)))
    for (u0, v0), (u1, v1) in zip(zip(us, vs), zip(us[1:], vs[1:])):
        if v0 <= t <= v1:
            cdf = u1 if v1 == v0 else u0 + (u1 - u0) * (t - v0) / (v1 - v0)
            return float(1 - cdf)
    return None


def _summ(dist: dict) -> dict:
    return {"median": _r(dist.get("median", dist.get("p50"))), "p10": _r(dist.get("p10")), "p25": _r(dist.get("p25")),
            "p75": _r(dist.get("p75")), "p90": _r(dist.get("p90")), "mean": _r(dist.get("mean"))}


def _quantiles(dist: dict) -> dict:
    """The engine's quantiles, kept so the board can price any book line (p_ge)."""
    return {k: _r(dist[k], 2) for k, _ in QKEYS if k in dist and dist[k] is not None}


LINE_ENGINES = ("sim_v7_mc", "spatial")   # engines averaged for the chance of the over at a book's line


def p_over_line(entry: dict, line: float) -> dict:
    """Chance each engine (and their blend) gives of going over a book line, from the feed's kept quantiles/thresholds.
    A line like 69.5 means 70+ for whole yards."""
    t = math.floor(line) + 1 if line == math.floor(line) + 0.5 else line
    by = {}
    for name, e in entry.items():
        if isinstance(e, dict) and "q" in e:
            p = p_ge(e["q"], t, {float(k): v for k, v in (e.get("ex") or {}).items()} or None)
            if p is not None:
                by[name] = round(p, 3)
    use = [by[n] for n in LINE_ENGINES if n in by]
    return {"blend": round(sum(use) / len(use), 3) if use else None, "by_engine": by}


def _load(path):
    with open(path) as f:
        return json.load(f)


def collect(gid: str, sim_v7_path=None, sp_path=None, dooe_path=None, *, documents=None) -> dict:
    """Per-player, per-market engine summaries for one game."""
    players: dict[str, dict] = {}

    def slot(pid, name, team, pos):
        key = pid or _norm(name)
        p = players.setdefault(key, {"player_id": pid, "player": name, "team": team, "pos": pos, "markets": {}})
        return p

    engines_used = {}
    inputs = documents if documents is not None else {
        key: _load(path) for key, path in
        (("sim_v7", sim_v7_path), ("spatial", sp_path), ("dooe", dooe_path))
        if path and os.path.exists(path)
    }
    if "sim_v7" in inputs:
        doc = inputs["sim_v7"]
        engines_used["sim_v7_mc"] = {"source_cutoff": next((r.get("source_cutoff") for r in doc["unconditional_records"]), None)}
        for r in doc["unconditional_records"]:
            if r.get("method") != "mc" or r.get("market") not in MARKETS or not r.get("player_id"):
                continue
            d = r["distribution"]
            ex = {a["threshold"]: a["probability"] for a in r.get("audit_threshold_probabilities", [])}
            m = slot(r["player_id"], r.get("player_name"), r.get("team"), r.get("position"))["markets"].setdefault(r["market"], {})
            m["sim_v7_mc"] = dict(_summ(d), _ex=ex, _d=d)
    if "spatial" in inputs:
        doc = inputs["spatial"]
        engines_used["spatial"] = {"source_cutoff": doc["meta"].get("cutoff"), "mode": "matchup"}
        for r in doc["records"]:
            if r.get("method") != "sp" or r.get("scenario") != "unconditional" or r.get("mode") != "matchup" or r.get("market") not in MARKETS:
                continue
            d = r["distribution"]
            m = slot(r.get("player_id"), r.get("player_name"), r.get("team"), r.get("position"))["markets"].setdefault(r["market"], {})
            m["spatial"] = dict(_summ(d), _ex=None, _d=d)
    if "dooe" in inputs:
        doc = inputs["dooe"]
        engines_used["dooe"] = {"source_cutoff": doc["meta"].get("cutoff"), "variant": "V3_dynamic"}
        for r in doc["records"]:
            if r.get("method") != "V3_dynamic" or r.get("scenario") != "unconditional" or r.get("market") not in MARKETS or not r.get("player_id"):
                continue
            d = r["distribution"]
            ex = {float(k) + 0.5: v for k, v in (d.get("p_over") or {}).items()}   # P(X > 89.5) = P(X >= 90) for counts
            m = slot(r["player_id"], r.get("player_name"), r.get("team"), r.get("position"))["markets"].setdefault(r["market"], {})
            m["dooe"] = dict(_summ(d), _ex=ex, _d=d)
    # merge name-keyed rows into id-keyed rows when a later engine lacked the id
    by_name = {}
    for k, p in list(players.items()):
        n = _norm(p["player"])
        if n in by_name and by_name[n] != k:
            tgt = players[by_name[n]]
            for mk, eng in p["markets"].items():
                tgt["markets"].setdefault(mk, {}).update(eng)
            del players[k]
        else:
            by_name[n] = k
    return {"players": list(players.values()), "engines": engines_used}


def finish(gid: str, col: dict, built_from: dict) -> dict:
    out = []
    for p in col["players"]:
        row = {k: p[k] for k in ("player_id", "player", "team", "pos")}
        row["markets"] = {}
        for mk, eng in p["markets"].items():
            meds = [e["median"] for e in eng.values() if e.get("median") is not None]
            entry = {name: dict({k: v for k, v in e.items() if not k.startswith("_")}, q=_quantiles(e["_d"]),
                                **({"ex": {str(k): v for k, v in e["_ex"].items()}} if e.get("_ex") else {}))
                     for name, e in eng.items()}
            entry["blend_median"] = _r(sum(meds) / len(meds)) if meds else None
            for qk in ("p25", "p75"):
                vs = [e[qk] for n, e in entry.items() if isinstance(e, dict) and n in LINE_ENGINES and e.get(qk) is not None]
                entry[f"blend_{qk}"] = _r(sum(vs) / len(vs)) if vs else None
            entry["engines_agree"] = (max(meds) - min(meds) <= max(10.0, 0.25 * max(meds))) if len(meds) >= 2 else None
            rule = CEILING_V2.get(mk)
            if rule:
                t = rule["threshold"]
                probs = {name: _r(p_ge(e["_d"], t, e.get("_ex")), 3) for name, e in eng.items()}
                use = [probs[n] for n in rule["engines"] if probs.get(n) is not None]
                pc = _r(sum(use) / len(use), 3) if use else None
                tier = None
                if pc is not None and pc >= rule["cut"]:
                    tier = "strong" if pc >= rule["cut"] * CEILING_V2["strong_multiple"] else "lean"
                entry["ceiling"] = {"threshold": t, "p": pc, "by_engine": probs, "flag": tier,
                                    "moderate_projection": bool(entry["blend_median"] is not None and entry["blend_median"] <= t - 20)}
            row["markets"][mk] = entry
        if row["markets"]:
            out.append(row)
    flags = sorted(({"player": r["player"], "team": r["team"], "pos": r["pos"], "market": mk, **m["ceiling"],
                     "blend_median": m.get("blend_median")}
                    for r in out for mk, m in r["markets"].items() if (m.get("ceiling") or {}).get("flag")),
                   key=lambda x: -x["p"])
    return {"schema": "engine-feed/1", "game_id": gid, "built_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "projection_ready": False, "status": "RESEARCH_ONLY_NOT_BETTING_ADVICE",
            "engines": col["engines"], "built_from": built_from,
            "ceiling_rule": CEILING_V2, "ceiling_record_2026": CEILING_RECORD,
            "ceiling_flags": flags, "players": out}


def _personnel_binding(gid, documents, digests, supplied, require_full):
    sim_game = documents.get("sim_v7", {}).get("meta", {}).get("game", {})
    scenario = sim_game.get("personnel_scenario") or {}
    downstream = {name: d.get("meta", {}) for name, d in documents.items() if name != "sim_v7"}
    marker = ("personnel_receipt" in sim_game or "ledger_fingerprint" in scenario or
              any("personnel_receipt" in meta for meta in downstream.values()))
    if not (require_full or marker):
        return None
    if supplied - documents.keys():
        raise PersonnelError(f"{gid}: missing supplied canonical feed artifact")
    if require_full and set(documents) != {"sim_v7", "spatial", "dooe"}:
        raise PersonnelError(f"{gid}: canonical feed requires SIM V7, Spatial and DOOE")
    receipt = verified_frozen_personnel(sim_game)
    if not receipt or sim_game.get("game_id") != gid or not sim_game.get("cutoff"):
        raise PersonnelError(f"{gid}: canonical feed lacks matching verified SIM V7")
    for name, meta in downstream.items():
        if (meta.get("personnel_receipt") != receipt or meta.get("game_id") != gid or
                meta.get("cutoff") != sim_game["cutoff"] or
                meta.get("frozen_input_sha256") != digests["sim_v7"]):
            raise PersonnelError(f"{gid}: {name} receipt does not match frozen SIM V7")
    return {"personnel_receipt": receipt, "source_artifact_sha256": digests,
            "personnel_binding_complete": set(documents) == {"sim_v7", "spatial", "dooe"}}


def build(gid, sim_dir=None, sp_dir=None, dooe_dir=None, out_dir="dashboard/engine_feed",
          *, require_personnel_binding=False) -> str:
    paths = {"sim_v7": sim_dir and os.path.join(sim_dir, f"{gid}.sim_v7.json"),
             "spatial": sp_dir and os.path.join(sp_dir, f"{gid}.sp.json"),
             "dooe": dooe_dir and os.path.join(dooe_dir, f"{gid}.dooe.json")}
    supplied = {name for name, path in paths.items() if path}
    existing = {name: path for name, path in paths.items() if path and os.path.exists(path)}
    documents, digests = {}, {}
    for name, path in existing.items():
        with open(path, "rb") as f:
            raw = f.read()
        documents[name], digests[name] = json.loads(raw), sha256(raw).hexdigest()
    binding = _personnel_binding(gid, documents, digests, supplied, require_personnel_binding)
    col = collect(gid, documents=documents)
    if not col["players"]:
        raise SystemExit(f"{gid}: no engine output found in {paths}")
    if binding:
        excluded = set(documents["sim_v7"]["meta"]["game"].get("exclude", ()))
        if any(row["player_id"] in excluded for row in col["players"]):
            raise PersonnelError(f"{gid}: canonical feed includes excluded player")
    doc = finish(gid, col, existing)
    if binding:
        doc.update(binding)
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, f"{gid}.json")
    with open(path, "w") as f:
        json.dump(doc, f, indent=1)
    return path


def _sh(cmd, log):
    print("+", " ".join(cmd), flush=True)
    with open(log, "a") as f:
        subprocess.run(cmd, check=True, stdout=f, stderr=subprocess.STDOUT, env=dict(os.environ, PYTHONPATH="."))


def run(games, cutoff, n, work, out_dir, skip_dooe=False):
    """Runs each engine game by game, so one game's failure (e.g. a starter the board lists as out) never stops the
    slate; finished engine outputs are reused, so a re-run only does what is missing."""
    os.makedirs(work, exist_ok=True)
    sim, sp, do = (os.path.join(work, x) for x in ("sim_v7", "sp", "dooe"))
    log = os.path.join(work, "engines.log")
    py = sys.executable
    wrote, failed = [], {}
    for g in games:
        try:
            if not os.path.exists(os.path.join(sim, f"{g}.sim_v7.json")):
                _sh([py, "-m", "engines.sim_v7.cli", "run", "--game", g, "--n", str(n), "--out", sim, "--cutoff", cutoff], log)
            if not os.path.exists(os.path.join(sp, f"{g}.sp.json")):
                _sh([py, "-m", "engines.spatial.slate", "--frozen", sim, "--cutoff", cutoff, "--n", str(n), "--out", sp, "--games", g], log)
            if not skip_dooe and not os.path.exists(os.path.join(do, f"{g}.dooe.json")):
                _sh([py, "-m", "engines.dooe.slate", "--frozen", sim, "--cutoff", cutoff, "--n", str(n), "--out", do, "--games", g], log)
            wrote.append(build(g, sim, sp, None if skip_dooe else do, out_dir))
        except (subprocess.CalledProcessError, SystemExit, PersonnelError) as e:
            failed[g] = str(e)[:300]
            print(f"{g}: FAILED, see {log}", flush=True)
    if failed:
        with open(os.path.join(work, "failed.json"), "w") as f:
            json.dump(failed, f, indent=1)
    return wrote


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("run")
    r.add_argument("--games", nargs="+", required=True)
    r.add_argument("--cutoff", required=True, help="first date NOT used by any fitted input (the game date)")
    r.add_argument("--n", type=int, default=100_000)
    r.add_argument("--work", required=True)
    r.add_argument("--out", default="dashboard/engine_feed")
    r.add_argument("--skip-dooe", action="store_true", help="DOOE takes ~3.5 min a game; the ceiling flag does not use it")
    b = sub.add_parser("build")
    b.add_argument("--sim-v7")
    b.add_argument("--sp")
    b.add_argument("--dooe")
    b.add_argument("--games", nargs="*")
    b.add_argument("--out", default="dashboard/engine_feed")
    b.add_argument("--require-personnel-binding", action="store_true",
                   help="Refuse legacy/partial inputs; require matched SIM V7, Spatial and DOOE evidence")
    a = ap.parse_args(argv)
    if a.cmd == "run":
        for p in run(a.games, a.cutoff, a.n, a.work, a.out, a.skip_dooe):
            print("wrote", p)
    else:
        games = a.games
        if not games:
            src = a.sim_v7 or a.sp or a.dooe
            games = sorted({f.split(".")[0] for f in os.listdir(src) if f.endswith(".json") and f.count("_") >= 3 and f[:4].isdigit()})
        for g in games:
            print("wrote", build(g, a.sim_v7, a.sp, a.dooe, a.out,
                                 require_personnel_binding=a.require_personnel_binding))


if __name__ == "__main__":
    main()
