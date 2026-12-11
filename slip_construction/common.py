"""Shared helpers: odds math, paths, provenance, Wilson ranges."""
from __future__ import annotations

import hashlib
import json
import math
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
PKG = Path(__file__).resolve().parent
REPORTS = PKG / "reports"
LESSONS = PKG / "lessons"
ET = ZoneInfo("America/New_York")
UNKNOWN = "unknown"

# Markets that may never appear on a generated slip (Rico's standing rules).
BANNED_MARKETS = {"pass_yds", "passing_yards", "pass_yards", "pts_reb"}
RB_RUSH_MARKETS = {"rush_yds", "rushing_yards", "rush_rec_yds", "rush_attempts"}
TD_MARKETS = {"td_anytime", "td_2plus", "td_1h", "td_anytime_either"}

# Paths the generator refuses to write to (production slip/app outputs).
FORBIDDEN_OUTPUT_PARTS = ("pregame", "slips/out", "suave", "production", "app_feed", "publish")


def now_et() -> str:
    return datetime.now(timezone.utc).astimezone(ET).strftime("%Y-%m-%d %I:%M %p ET")


def implied(american) -> float | None:
    if american in (None, "", UNKNOWN):
        return None
    try:
        a = float(str(american).replace("+", ""))
    except ValueError:
        return None
    if a == 0:
        return None
    return abs(a) / (abs(a) + 100.0) if a < 0 else 100.0 / (a + 100.0)


def decimal(american) -> float | None:
    p = implied(american)
    if p is None:
        return None
    a = float(str(american).replace("+", ""))
    return 1 + (a / 100.0 if a > 0 else 100.0 / abs(a))


def american_from_p(p: float) -> int:
    if p <= 0 or p >= 1:
        raise ValueError("p must be in (0,1)")
    return round(-100 * p / (1 - p)) if p >= 0.5 else round(100 * (1 - p) / p)


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return None
    ph = k / n
    d = 1 + z * z / n
    c = (ph + z * z / (2 * n)) / d
    h = z * math.sqrt(ph * (1 - ph) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 3), round(c + h, 3)]


def rate(k: int, n: int) -> dict:
    return {"hit": k, "n": n, "rate": round(k / n, 3) if n else UNKNOWN, "wilson95": wilson(k, n) or UNKNOWN}


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def git_time_et(path: Path) -> str:
    """Last commit time of a repo file, in ET. 'unknown' if not committed."""
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%cI", "--", str(path)], cwd=ROOT,
                             capture_output=True, text=True, timeout=30).stdout.strip()
    except Exception:
        out = ""
    if not out:
        return UNKNOWN
    return datetime.fromisoformat(out).astimezone(ET).strftime("%Y-%m-%d %I:%M %p ET")


def provenance(path: Path, rows: int | None = None) -> dict:
    p = Path(path)
    rel = str(p.resolve().relative_to(ROOT)) if p.resolve().is_relative_to(ROOT) else str(p)
    return {"path": rel, "sha256": sha256(p), "committed_et": git_time_et(p), "rows": rows}


def fnum(x):
    if x in (None, "", UNKNOWN):
        return None
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return None if math.isnan(v) else v


def dump(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=1, sort_keys=False, default=str) + "\n")


def guard_output(path: Path) -> Path:
    """Shadow guard: inside the repo, outputs may only go under slip_construction/reports or lessons."""
    p = Path(path).resolve()
    low = str(p).lower()
    if p.is_relative_to(ROOT):
        if not (p.is_relative_to(REPORTS) or p.is_relative_to(LESSONS)):
            raise RuntimeError(f"SHADOW_GUARD: refusing to write outside slip_construction/reports|lessons: {p}")
    elif any(part in low for part in FORBIDDEN_OUTPUT_PARTS):
        raise RuntimeError(f"SHADOW_GUARD: refusing production-looking path: {p}")
    return p
