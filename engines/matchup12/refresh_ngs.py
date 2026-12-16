"""Pull the newest nflverse injury report and Next Gen Stats weekly files (passing / receiving / rushing) as NEW timestamped files.

Raw files are never overwritten: each pull is data/historical/nflverse/charting/ngs_<kind>_pulled_<UTC>.parquet with
a provenance json. data.py always reads the newest pull. Skips a kind when the newest stored file is identical.

    python -m engines.matchup12.refresh_ngs
"""
from __future__ import annotations

import glob
import hashlib
import io
import json
import os
import urllib.request
from datetime import datetime, timezone

import pandas as pd

from .data import NV

URL = "https://github.com/nflverse/nflverse-data/releases/download/nextgen_stats/ngs_{kind}.parquet"


def pull(kind: str) -> str | None:
    with urllib.request.urlopen(URL.format(kind=kind), timeout=60) as r:
        body = r.read()
        last_mod = r.headers.get("Last-Modified")
    sha = hashlib.sha256(body).hexdigest()
    prev = sorted(glob.glob(os.path.join(NV, f"charting/ngs_{kind}_pulled_*.parquet")))
    if prev and hashlib.sha256(open(prev[-1], "rb").read()).hexdigest() == sha:
        return None
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%MZ")
    dst = os.path.join(NV, f"charting/ngs_{kind}_pulled_{stamp}.parquet")
    with open(dst, "wb") as f:
        f.write(body)
    df = pd.read_parquet(io.BytesIO(body))
    s26 = df[df.season == df.season.max()]
    json.dump({"file": os.path.relpath(dst, os.path.join(NV, "../../..")), "source_url": URL.format(kind=kind),
               "publisher": "nflverse (CC-BY 4.0)", "source_last_modified": last_mod,
               "pulled_utc": datetime.now(timezone.utc).isoformat(), "sha256": sha, "rows": int(len(df)),
               "latest_season": int(df.season.max()), "latest_season_max_week": int(s26.week.max())},
              open(dst + ".provenance.json", "w"), indent=1)
    return dst


def pull_injuries(season: int = 2026) -> str | None:
    url = f"https://github.com/nflverse/nflverse-data/releases/download/injuries/injuries_{season}.parquet"
    with urllib.request.urlopen(url, timeout=60) as r:
        body, last_mod = r.read(), r.headers.get("Last-Modified")
    sha = hashlib.sha256(body).hexdigest()
    prev = sorted(glob.glob(os.path.join(NV, f"injuries/injuries_{season}_pulled_*.parquet")))
    if prev and hashlib.sha256(open(prev[-1], "rb").read()).hexdigest() == sha:
        return None
    dst = os.path.join(NV, f"injuries/injuries_{season}_pulled_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%MZ')}.parquet")
    with open(dst, "wb") as f:
        f.write(body)
    df = pd.read_parquet(io.BytesIO(body))
    json.dump({"source_url": url, "publisher": "nflverse (CC-BY 4.0)", "source_last_modified": last_mod,
               "pulled_utc": datetime.now(timezone.utc).isoformat(), "sha256": sha, "rows": int(len(df)),
               "max_week": int(df.week.max())}, open(dst + ".provenance.json", "w"), indent=1)
    return dst


def main():
    try:
        print("injuries", pull_injuries() or "unchanged")
    except Exception as e:
        print("injuries FAILED", e)
    for k in ("passing", "receiving", "rushing"):
        try:
            print(k, pull(k) or "unchanged")
        except Exception as e:          # network or format problem: keep the last good file, say so
            print(k, "FAILED", e)


if __name__ == "__main__":
    main()
