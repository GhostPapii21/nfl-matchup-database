"""Load the free public datasets the breakdown needs (nflverse releases + files already in the repo).

Search order for each nflverse file: --data-dir, then pregame/.cache (what the packet workflow downloads),
parquet first then csv / csv.gz. With fetch=True a missing file is downloaded from the public nflverse
release into the data dir. Nothing here needs a key or costs credits.
"""
from __future__ import annotations

import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
NFLVERSE = "https://github.com/nflverse/nflverse-data/releases/download"
FILES = {
    "games": ("games", "schedules/games.parquet"),
    "pbp": ("play_by_play_{s}", "pbp/play_by_play_{s}.parquet"),
    "stats": ("stats_player_week_{s}", "stats_player/stats_player_week_{s}.parquet"),
    "snaps": ("snap_counts_{s}", "snap_counts/snap_counts_{s}.parquet"),
    "ftn": ("ftn_charting_{s}", "ftn_charting/ftn_charting_{s}.parquet"),
    "pfr_def": ("advstats_week_def_{s}", "pfr_advstats/advstats_week_def_{s}.parquet"),
    "injuries": ("injuries_{s}", "injuries/injuries_{s}.parquet"),
    "ngs_rec": ("ngs_receiving", "nextgen_stats/ngs_receiving.parquet"),
}
REQUIRED = ("games", "pbp", "stats")
REPO_FALLBACK = {"ngs_rec": ROOT / "data" / "historical" / "nflverse" / "charting" / "ngs_receiving.parquet"}


def _find(dirs, stem):
    for d in dirs:
        for ext in (".parquet", ".csv.gz", ".csv"):
            p = Path(d) / f"{stem}{ext}"
            if p.is_file():
                return p
    return None


def _read(p: Path) -> pd.DataFrame:
    return pd.read_parquet(p) if p.suffix == ".parquet" else pd.read_csv(p, low_memory=False)


def load(season: int, data_dir: str | None = None, fetch: bool = False) -> dict:
    dirs = [d for d in (data_dir, os.environ.get("RECEIVER_BREAKDOWN_DATA"), ROOT / "pregame" / ".cache") if d]
    out = {"_sources": {}}
    for key, (stem, rel) in FILES.items():
        stem = stem.format(s=season)
        url = f"{NFLVERSE}/{rel.format(s=season)}"
        p = _find(dirs, stem)
        status = "local"
        if p is None and fetch:
            dest = Path(dirs[0]) / Path(rel.format(s=season)).name
            try:
                dest.parent.mkdir(parents=True, exist_ok=True)
                with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "receiver-breakdown/1 (research)"}), timeout=120) as r:
                    dest.write_bytes(r.read())
                p, status = dest, "downloaded"
            except Exception as exc:  # noqa: BLE001
                status = f"fetch_failed: {type(exc).__name__}"
        if p is None and key in REPO_FALLBACK and REPO_FALLBACK[key].is_file():
            p, status = REPO_FALLBACK[key], "repo_copy"
        if p is None:
            if key in REQUIRED:
                raise SystemExit(f"receiver_breakdown: required dataset '{key}' not found in {dirs} ({status})")
            out[key] = None
            out["_sources"][key] = {"path": None, "url": url, "status": status or "missing"}
            continue
        out[key] = _read(p)
        mt = datetime.fromtimestamp(p.stat().st_mtime, tz=timezone.utc).isoformat(timespec="seconds")
        try:
            rel_p = str(p.resolve().relative_to(ROOT))
        except ValueError:
            rel_p = str(p)
        out["_sources"][key] = {"path": rel_p, "url": url, "status": status, "file_mtime_utc": mt}
    return out
