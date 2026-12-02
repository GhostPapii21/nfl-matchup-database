"""Weekly archive of every engine's full predictive distribution, for later Equation L stacking.

Each engine's existing `summarize()` adds a `dense` block ONLY when SIM_DENSE_DIST=1 is set (default off: outputs are
byte-for-byte what they were). `dense` holds 101 quantiles (0.5%, 1%, ..., 99%, 99.5%) and, for count-like draws
with at most 80 distinct values, the exact probability mass function. `archive` then copies the unconditional
player/team records of sim_v7 (mc, gr; bias is a recalibration of mc and is skipped), spatial (sp) and DOOE into one
parquet per game with a manifest (source sha256, code sha256, git head, cutoff, trial counts).

    SIM_DENSE_DIST=1 python -m engines.board_feed run --games G ... --cutoff D --work runs/archive_D --out runs/archive_D/feed
    python -m engines.dist_archive archive --work runs/archive_D --season 2026 --week 13 --out data/archive/method_quantiles
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import os
import subprocess
from pathlib import Path

import numpy as np
import pandas as pd

LEVELS = np.round(np.concatenate([[0.005], np.arange(1, 100) / 100, [0.995]]), 3)
PMF_MAX_SUPPORT = 80
ROOT = Path(__file__).resolve().parents[1]
CODE = ["engines/dist_archive.py", "engines/sim_v7/engine.py", "engines/sim_v7/cli.py", "engines/spatial/sim.py",
        "engines/spatial/slate.py", "engines/dooe/slate.py", "engines/dooe/engine.py"]
SKIP_METHODS = {"bias"}


def enabled() -> bool:
    return os.environ.get("SIM_DENSE_DIST") == "1"


def dense(x) -> dict:
    x = np.asarray(x, dtype=float)
    d = {"levels": "0.005,0.01..0.99,0.995", "q": [round(float(v), 3) for v in np.quantile(x, LEVELS)], "n": int(len(x))}
    if len(x) and np.all(np.isfinite(x)) and np.all(x == np.round(x)):
        v, c = np.unique(x, return_counts=True)
        if len(v) <= PMF_MAX_SUPPORT:
            d["pmf"] = {str(int(a)): round(float(b) / len(x), 6) for a, b in zip(v, c)}
    return d


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _records(path: Path, engine: str):
    d = json.loads(path.read_text())
    recs = d.get("unconditional_records", []) + [r for r in d.get("records", []) if r.get("scenario") == "unconditional"] \
        if engine == "sim_v7" else [r for r in d.get("records", []) if r.get("scenario") == "unconditional"]
    out = []
    for r in recs:
        m = r.get("method", engine)
        dist = r.get("distribution") or {}
        if m in SKIP_METHODS or "dense" not in dist:
            continue
        out.append({"game_id": r.get("game_id") or d.get("meta", {}).get("game_id"), "engine": engine, "method": m,
                    "mode": r.get("mode"), "player_id": r.get("player_id"), "player_name": r.get("player_name"),
                    "team": r.get("team"), "market": r.get("market"), "mean": dist.get("mean"), "sd": dist.get("sd"),
                    "trials": dist["dense"]["n"], "q": dist["dense"]["q"],
                    "pmf": json.dumps(dist["dense"].get("pmf")) if dist["dense"].get("pmf") else None,
                    "seed": r.get("seed"), "source_cutoff": r.get("source_cutoff")})
    return out


def archive(work: Path, season: int, week: int, out: Path):
    files = {"sim_v7": sorted(work.rglob("*.sim_v7.json")), "sp": sorted(work.rglob("*.sp.json")),
             "dooe": sorted(work.rglob("*.dooe.json"))}
    rows, src = [], {}
    for eng, fs in files.items():
        for f in fs:
            r = _records(f, eng)
            rows += r
            src[str(f.relative_to(work))] = {"sha256": sha(f), "records_with_dense": len(r)}
    if not rows:
        raise SystemExit("no records with a dense block: run the engines with SIM_DENSE_DIST=1")
    R = pd.DataFrame(rows)
    dest = out / str(season) / f"wk{week:02d}"
    dest.mkdir(parents=True, exist_ok=True)
    for g, sub in R.groupby("game_id"):
        sub.reset_index(drop=True).to_parquet(dest / f"{g}.parquet", index=False)
    try:
        head = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    except Exception:
        head = None
    man = {"season": season, "week": week, "archived_utc": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "git_head": head, "levels": [float(v) for v in LEVELS], "pmf_max_support": PMF_MAX_SUPPORT,
           "cutoffs": sorted({str(c) for c in R.source_cutoff.dropna()}),
           "counts": R.groupby(["engine", "method"]).size().rename("records").reset_index().to_dict("records"),
           "games": sorted(R.game_id.unique().tolist()), "sources": src,
           "code_sha256": {c: sha(ROOT / c) for c in CODE if (ROOT / c).exists()},
           "note": "unconditional scenario only; sim_v7 'bias' skipped (recalibration of mc, not a method); "
                   "projection_ready stays false"}
    (dest / "manifest.json").write_text(json.dumps(man, indent=1))
    return man


def main(argv=None):
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("archive")
    a.add_argument("--work", required=True)
    a.add_argument("--season", type=int, required=True)
    a.add_argument("--week", type=int, required=True)
    a.add_argument("--out", default="data/archive/method_quantiles")
    x = ap.parse_args(argv)
    m = archive(Path(x.work), x.season, x.week, Path(x.out))
    print(json.dumps({k: m[k] for k in ("season", "week", "games", "counts", "cutoffs")}, indent=1))


if __name__ == "__main__":
    main()
