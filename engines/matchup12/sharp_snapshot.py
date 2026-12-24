"""Dated snapshots of Sharp Football Analysis' free public team tables (light use: 5 pages, at most once a day).

    python -m engines.matchup12.sharp_snapshot          # data/coverage/sharp_snapshots/<UTC date>/

Pages (team level, season to date, no weekly splits on the free pages):
  nfl-coverage-schemes            man %, zone %, middle closed (single high) %, middle open (two high) %
  nfl-coverage-stats-by-position  yards per target allowed to WR / TE / RB, to OUTSIDE and to SLOT receivers
  nfl-defensive-tendencies        blitz %, light box %, heavy box %, sub package %
  nfl-defensive-line-stats        pressure %, no-blitz pressure %, yards before contact per RB rush, stuff %
  nfl-offensive-tendencies-stats  motion %, play action %, air yards / att, shotgun %, no huddle %
Raw HTML is kept next to the parsed CSV (never overwritten; a new date = a new folder). A snapshot may be used for a
game only if it was pulled before that game's kickoff (`asof`), so a walk-forward test can only use the dated
snapshots that exist (2026-12-01 coverage schemes, and every pull from 2026-12-16 on).
"""
from __future__ import annotations

import glob
import hashlib
import json
import os
import re
import urllib.request
from datetime import datetime, timezone

import pandas as pd

from pregame.coverage_rates import NAME2AB, _Table

from .data import REPO

BASE = "https://www.sharpfootballanalysis.com/stats-nfl/{page}/"
PAGES = ("nfl-coverage-schemes", "nfl-coverage-stats-by-position", "nfl-defensive-tendencies",
         "nfl-defensive-line-stats", "nfl-offensive-tendencies-stats")
DIR = os.path.join(REPO, "data/coverage/sharp_snapshots")
UA = {"User-Agent": "Mozilla/5.0 (research; nfl-matchup-database)"}


def _slug(h):
    return re.sub(r"[^a-z0-9]+", "_", h.lower()).strip("_")


def parse(html: str) -> tuple[pd.DataFrame, str | None]:
    t = _Table()
    t.feed(html)
    head = [_slug(h) for h in t.head]
    rows = [r for r in t.rows if r and r[0] in NAME2AB]
    df = pd.DataFrame([r[:len(head)] for r in rows], columns=head[:len(rows[0])] if rows else head)
    df.insert(0, "team_abbr", df.iloc[:, 0].map(NAME2AB))
    for c in df.columns[2:]:
        df[c] = pd.to_numeric(df[c].str.replace("%", ""), errors="coerce")
    m = re.search(r"Updated:\s*([A-Z][a-z]+ \d{1,2})", html)
    return df, (m.group(1) if m else None)


def pull(pages=PAGES) -> str:
    now = datetime.now(timezone.utc)
    out = os.path.join(DIR, now.strftime("%Y-%m-%d"))
    os.makedirs(out, exist_ok=True)
    prov = {"pulled_utc": now.isoformat(), "publisher": "Sharp Football Analysis (free public tables)", "pages": {}}
    for p in pages:
        url = BASE.format(page=p)
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
            html = r.read().decode("utf-8", "ignore")
        open(os.path.join(out, f"{p}.html"), "w").write(html)
        df, upd = parse(html)
        df.to_csv(os.path.join(out, f"{p}.csv"), index=False)
        prov["pages"][p] = {"url": url, "updated_on_page": upd, "teams": int(len(df)), "columns": list(df.columns),
                            "sha256_html": hashlib.sha256(html.encode()).hexdigest()}
    json.dump(prov, open(os.path.join(out, "provenance.json"), "w"), indent=1)
    return out


def asof(cutoff_utc: str | None = None) -> dict:
    """Newest snapshot folder pulled strictly before cutoff (ISO UTC); {page: DataFrame indexed by team_abbr}."""
    dirs = []
    for d in sorted(glob.glob(os.path.join(DIR, "*/provenance.json"))):
        pu = json.load(open(d))["pulled_utc"]
        if cutoff_utc is None or pu < cutoff_utc:
            dirs.append((pu, os.path.dirname(d)))
    if not dirs:
        return {}
    d = dirs[-1][1]
    out = {"_dir": d, "_pulled_utc": dirs[-1][0]}
    for p in PAGES:
        f = os.path.join(d, f"{p}.csv")
        if os.path.exists(f):
            out[p] = pd.read_csv(f).set_index("team_abbr")
    return out


def main():
    print(pull())


if __name__ == "__main__":
    main()
