"""Weekly NGS receiving pull/cache + walk-forward loader (Rico t1240u / t1241u). Free nflverse release, no key.

    python -m analysis.receiver_layers.ngs_pull            # download, store dated snapshot + manifest
    python -m analysis.receiver_layers.ngs_pull --check    # print the latest snapshot's manifest

Snapshots: data/ngs_snapshots/ngs_receiving_<YYYY-MM-DD_HHMM>ET.parquet with a manifest JSON beside each (pull time
in ET, source URL, sha256, rows, max week per season). Existing snapshots are never overwritten or deleted.

Walk-forward loader: load_walk_forward(season, game_week, cutoff_et=None) returns weekly REG rows with
1 <= week < game_week from the newest snapshot pulled before cutoff_et (if given). Week 0 rows are season totals
that include later weeks and are always dropped.
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import urllib.request
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
SNAP_DIR = ROOT / "data" / "ngs_snapshots"
URL = "https://github.com/nflverse/nflverse-data/releases/download/nextgen_stats/ngs_receiving.parquet"
ET = ZoneInfo("America/New_York")
KEEP = ["season", "season_type", "week", "player_gsis_id", "player_display_name", "player_position", "team_abbr",
        "avg_separation", "avg_cushion", "avg_intended_air_yards", "percent_share_of_intended_air_yards",
        "avg_yac_above_expectation", "targets", "receptions", "yards"]


def pull(snap_dir: Path = SNAP_DIR, skip_if_unchanged: bool = False) -> Path | None:
    req = urllib.request.Request(URL, headers={"User-Agent": "receiver-layers/1 (research)"})
    with urllib.request.urlopen(req, timeout=120) as r:
        raw = r.read()
    sha = hashlib.sha256(raw).hexdigest()
    if skip_if_unchanged:
        prev = snapshots(snap_dir)
        if prev and prev[-1].get("sha256_download") == sha:
            print(f"unchanged since {prev[-1]['pulled_at_et']}; no new snapshot")
            return None
    now = datetime.now(ET)
    df = pd.read_parquet(io.BytesIO(raw))
    snap_dir.mkdir(parents=True, exist_ok=True)
    stem = f"ngs_receiving_{now:%Y-%m-%d_%H%M}ET"
    out = snap_dir / f"{stem}.parquet"
    if out.exists():
        raise SystemExit(f"{out} exists; not overwriting")
    df.to_parquet(out, index=False)
    reg = df[(df.season_type == "REG") & (df.week >= 1)]
    man = {"file": str(out.relative_to(ROOT)), "source_url": URL, "publisher": "nflverse (CC-BY 4.0), NFL Next Gen Stats",
           "pulled_at_et": now.strftime("%Y-%m-%d %I:%M %p ET"), "pulled_at_iso": now.isoformat(timespec="seconds"),
           "sha256_download": sha, "rows": int(len(df)),
           "max_week_by_season_reg": {int(k): int(v) for k, v in reg.groupby("season").week.max().items()},
           "note": "week 0 rows = season totals (include later weeks); never used as features"}
    (snap_dir / f"{stem}.manifest.json").write_text(json.dumps(man, indent=1))
    return out


def snapshots(snap_dir: Path = SNAP_DIR) -> list[dict]:
    out = []
    for m in sorted(snap_dir.glob("ngs_receiving_*.manifest.json")):
        j = json.loads(m.read_text())
        j["_pulled"] = datetime.fromisoformat(j["pulled_at_iso"])
        j["_path"] = ROOT / j["file"]
        out.append(j)
    return sorted(out, key=lambda j: j["_pulled"])


def load_walk_forward(season: int, game_week: int, cutoff_et: datetime | None = None,
                      snap_dir: Path = SNAP_DIR) -> pd.DataFrame:
    snaps = [s for s in snapshots(snap_dir) if cutoff_et is None or s["_pulled"] < cutoff_et]
    if not snaps:
        return pd.DataFrame(columns=KEEP)  # unknown, not zero
    s = snaps[-1]
    df = pd.read_parquet(s["_path"])
    df = df[(df.season == season) & (df.season_type == "REG") & (df.week >= 1) & (df.week < game_week)]
    df = df[[c for c in KEEP if c in df.columns]].copy()
    df["snapshot_pulled_at_et"] = s["pulled_at_et"]
    return df


def player_profile(df: pd.DataFrame, gsis_id: str, min_targets: int = 10) -> dict:
    """Target-weighted separation/cushion/air yards for one player from walk-forward rows; {} if unknown."""
    me = df[df.player_gsis_id == gsis_id]
    if me.targets.sum() < min_targets:
        return {}
    w = me.targets
    f = lambda c: float((me[c] * w).sum() / w.sum())
    return {"ngs_avg_separation": f("avg_separation"), "ngs_avg_cushion": f("avg_cushion"),
            "ngs_avg_intended_air_yards": f("avg_intended_air_yards"),
            "ngs_avg_yac_above_expectation": f("avg_yac_above_expectation"), "ngs_weeks": int(len(me)),
            "ngs_targets": int(w.sum())}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--skip-if-unchanged", action="store_true", help="exit without writing if the release file is byte-identical to the latest snapshot")
    a = ap.parse_args()
    if a.check:
        s = snapshots()
        print(json.dumps({k: v for k, v in s[-1].items() if not k.startswith("_")}, indent=1) if s else "no snapshots")
    else:
        p = pull(skip_if_unchanged=a.skip_if_unchanged)
        if p:
            print("wrote", p)
