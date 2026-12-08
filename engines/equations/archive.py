"""Weekly per-method distribution archive for future Equation L stacking (mc, gr, bias, sp, DOOE).

Reads the engine outputs a week's board feed already wrote (runs/board_feed_<date>/{sim_v7,sp,dooe}/*.json), never
re-runs an engine, and writes one compact long table per week:
    research/method_archive/<season>_wk<NN>/method_quantiles.parquet   (gzip)
    research/method_archive/<season>_wk<NN>/manifest.json              (source files + sha256, row counts, gaps)
Columns: game_id, method, variant (sp mode / DOOE variant), scenario, player_id, team, market, trial_count, seed,
mean, sd, p05, p10, p15, p20, p25, p50, p75, p90, p95, thresholds (JSON list of stored threshold probabilities),
source_cutoff, input_hash, calibration_status, source_file.
The engines persist summary quantiles and threshold probabilities, not raw trials, so the archive holds what exists:
'full distribution evidence' here means every stored quantile and every stored threshold probability. A game with no
engine output is listed under gaps (fail closed), never filled.

  python -m engines.equations.archive week --season 2026 --week 13 \
      --feeds runs/board_feed_2026-12-03 runs/board_feed_2026-12-06 --out research/method_archive/2026_wk13
  python -m engines.equations.archive walkforward --out research/method_archive/walkforward
"""
from __future__ import annotations

import argparse
import ast
import glob
import hashlib
import json
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import common as CM

QCOLS = ["p05", "p10", "p15", "p20", "p25", "p50", "p75", "p90", "p95"]
ALIAS = {"p5": "p05", "median": "p50"}


def _sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def _parse(v):
    if isinstance(v, (dict, list)) or v is None:
        return v
    try:
        return ast.literal_eval(v) if isinstance(v, str) else v
    except (ValueError, SyntaxError):
        return None


def _row(rec, method, variant, scenario, src):
    d = _parse(rec.get("distribution")) or {}
    d = {ALIAS.get(k, k): v for k, v in d.items()}
    th = _parse(rec.get("audit_threshold_probabilities")) or []
    lp = _parse(rec.get("line_probabilities")) or []
    out = {"game_id": rec.get("game_id"), "method": method, "variant": variant, "scenario": scenario,
           "player_id": None if rec.get("player_id") in (None, "None") else rec.get("player_id"),
           "team": rec.get("team"), "market": rec.get("market"),
           "trial_count": int(float(rec.get("trial_count") or 0)), "seed": str(rec.get("seed")),
           "mean": d.get("mean"), "sd": d.get("sd"), **{c: d.get(c) for c in QCOLS},
           "thresholds": json.dumps({"stat_gte": th, "lines": lp}, default=str),
           "source_cutoff": rec.get("source_cutoff"), "input_hash": rec.get("input_hash"),
           "calibration_status": rec.get("calibration_status"), "source_file": src}
    return out


def week(season: int, wk: int, feeds: list, out: str) -> dict:
    rows, files, taken = [], [], set()   # first feed listed wins per (engine, game)

    def _first(kind, f):
        key = (kind, os.path.basename(f).split(".")[0])
        if key in taken:
            return False
        taken.add(key)
        return True

    for feed in feeds:
        for f in sorted(glob.glob(os.path.join(feed, "sim_v7", f"{season}_{wk:02d}_*.sim_v7.json"))):
            if not _first("sim_v7", f):
                continue
            J = json.load(open(f))
            files.append({"file": f, "sha256": _sha(f)})
            for rec in J.get("unconditional_records", []):
                rows.append(_row(rec, rec.get("method"), "unconditional", "unconditional", f))
            for rec in J.get("records", []):
                rows.append(_row(rec, rec.get("method"), "scenario", rec.get("scenario"), f))
        for f in sorted(glob.glob(os.path.join(feed, "sp", f"{season}_{wk:02d}_*.sp.json"))):
            if not _first("sp", f):
                continue
            J = json.load(open(f))
            files.append({"file": f, "sha256": _sha(f)})
            for rec in J.get("records", []):
                rows.append(_row(rec, "sp", rec.get("mode"), rec.get("scenario"), f))
        for f in sorted(glob.glob(os.path.join(feed, "dooe", f"{season}_{wk:02d}_*.dooe.json"))):
            if not _first("dooe", f):
                continue
            J = json.load(open(f))
            files.append({"file": f, "sha256": _sha(f)})
            for rec in J.get("records", []):
                rows.append(_row(rec, "dooe", rec.get("method"), rec.get("scenario"), f))
    df = pd.DataFrame(rows)
    for c in ["mean", "sd"] + QCOLS:
        df[c] = pd.to_numeric(df[c], errors="coerce").astype("float32")
    os.makedirs(out, exist_ok=True)
    pq = os.path.join(out, "method_quantiles.parquet")
    df.to_parquet(pq, compression="gzip", index=False)
    g = CM.load_games()
    sched = sorted(g[(g.season == season) & (g.week == wk)].game_id)
    have = df.groupby("method").game_id.unique().map(lambda a: sorted(set(a))).to_dict() if len(df) else {}
    gaps = {m: [x for x in sched if x not in set(have.get(m, []))] for m in ("mc", "gr", "sp", "dooe")}
    # cross-check: the board's engine feed says which engine files it used; flag games where that file is not the one archived
    feed_mismatch = {}
    used = {os.path.relpath(x["file"], CM.REPO) if os.path.isabs(x["file"]) else x["file"] for x in files}
    for f in sorted(glob.glob(os.path.join(CM.REPO, "dashboard", "engine_feed", f"{season}_{wk:02d}_*.json"))):
        bf = (json.load(open(f)).get("built_from") or {})
        miss = {k: v for k, v in bf.items() if v and v not in used}
        if miss:
            feed_mismatch[os.path.basename(f)[:-5]] = {"board_built_from_not_in_repo_or_not_archived": miss,
                                                       "exists_in_repo": {k: os.path.exists(os.path.join(CM.REPO, v)) for k, v in miss.items()}}
    man = {"season": season, "week": wk, "written_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "rows": int(len(df)), "rows_by_method": df.method.value_counts().to_dict() if len(df) else {},
           "games_by_method": {m: len(v) for m, v in have.items()}, "schedule_games": sched,
           "gaps_no_engine_output": gaps, "board_feed_mismatch": feed_mismatch, "file": pq, "file_sha256": _sha(pq), "file_bytes": os.path.getsize(pq),
           "sources": files,
           "note": "Summary quantiles + stored threshold probabilities only; raw trials are not persisted by the engines. "
                   "Missing games are listed, never imputed. bias = recalibrated mc (not an independent method)."}
    json.dump(man, open(os.path.join(out, "manifest.json"), "w"), indent=1)
    return man


def walkforward(out: str) -> dict:
    """Pre-evaluation-week per-method distributions that already exist on disk (for Eq L stacking fits)."""
    os.makedirs(out, exist_ok=True)
    srcs = {"runs/eq_vwx/bt24.parquet": "2024 wk10-18 (this PR)", "runs/simv7_wf/bt25.parquet": "2025 wk10-18",
            "runs/simv7_wf/bt26_fresh.parquet": "2026 wk4-12"}
    keep = ["rec_yds", "receptions", "targets", "rush_yds", "rush_att"]
    parts, files = [], []
    for rel, label in srcs.items():
        p = os.path.join(CM.REPO, rel)
        if not os.path.exists(p):
            continue
        b = pd.read_parquet(p)
        b = b[b.market.isin(keep)]
        for m in ("mc", "gr"):
            q = np.stack([CM.q_from_json(s) for s in b[f"{m}_q"]]).astype("float32")
            part = b[["season", "week", "game_id", "team", "player_id", "market", "actual", "proxy_line"]].copy()
            part["method"] = m
            part["q101"] = list(q)
            parts.append(part)
        files.append({"file": rel, "sha256": _sha(p), "block": label})
    df = pd.concat(parts, ignore_index=True)
    df["q101"] = df.q101.map(lambda a: a.tolist())
    pq = os.path.join(out, "simv7_mc_gr_q101.parquet")
    df.to_parquet(pq, compression="gzip", index=False)
    man = {"written_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "rows": int(len(df)),
           "file": pq, "file_sha256": _sha(pq), "file_bytes": os.path.getsize(pq), "sources": files,
           "also_available_not_copied": {"sp": "runs/spatial_wf/rows_hinge.parquet (P10/P50/P90 + fixed thresholds)",
                                         "dooe": "runs/dooe_wf/player_*.parquet (mean/P10/P50/P90/sd per method)"},
           "grid": "101 quantile levels 0.00..1.00"}
    json.dump(man, open(os.path.join(out, "manifest.json"), "w"), indent=1)
    return man


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("week")
    a.add_argument("--season", type=int, required=True)
    a.add_argument("--week", type=int, required=True)
    a.add_argument("--feeds", nargs="+", required=True)
    a.add_argument("--out", required=True)
    b = sp.add_parser("walkforward")
    b.add_argument("--out", required=True)
    x = ap.parse_args()
    m = week(x.season, x.week, x.feeds, x.out) if x.cmd == "week" else walkforward(x.out)
    print(json.dumps({k: v for k, v in m.items() if k != "sources"}, indent=1))
