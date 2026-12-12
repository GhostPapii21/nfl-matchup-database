"""Pro Football Reference advanced stats (via nflverse): one row per player per game, 2018 onward.

What it has (PFR charting, re-published by nflverse in the `pfr_advstats` release):
  rush : carries, yards before / after contact, broken tackles
  rec  : rushing + receiving broken tackles, drops, drop %, INTs when targeted, passer rating when targeted
  def  : per defender: targets in coverage, completions / yards / TDs / passer rating allowed, aDOT,
         air yards and YAC allowed, blitzes, hurries, pressures, sacks, tackles, missed tackles
  pass : QB drops, bad throws, pressures, blitzes faced, scrambles

Not in it: blown coverages, the assigned defender on routes that were not targeted, PFF-style grades.
PFR's broken-tackle counts run lower than PFF's "forced missed tackles" (different charters).

Store (raw stays raw, never overwritten):
  data/historical/nflverse/pfr_advstats/advstats_week_<kind>_<season>.parquet      2018-2025, complete seasons
  data/historical/nflverse/pfr_advstats/advstats_week_<kind>_<season>_pulled_<ts>.parquet
        current season: a new dated file only when the release changed (it updates daily)
  data/historical/nflverse/pfr_advstats/pfr_gsis_map.csv   pfr_id -> gsis_id from nflverse players
  each parquet has a .provenance.json (url, sha256, pulled time, weeks present)

    python -m postgame_review.pfr_adv backfill --seasons 2018 2019 ... 2025
    python -m postgame_review.pfr_adv refresh [--season 2026]          (also run by pbp_log refresh)

Terms: nflverse data is CC-BY 4.0; the numbers originate from Pro Football Reference charting. We read the
nflverse release files only (PFR's own site is not scraped; it blocks this server and asks bots not to).
"""
from __future__ import annotations

import argparse
import hashlib
import io
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "data/historical/nflverse/pfr_advstats"
REL = "https://github.com/nflverse/nflverse-data/releases/download"
KINDS = ("rush", "rec", "def", "pass")
PUBLISHER = "nflverse pfr_advstats release (CC-BY 4.0), source: Pro Football Reference charting"


def _get(url: str, timeout: int = 300) -> bytes:
    from .pbp_log import _get as g
    return g(url, timeout)


def _url(kind: str, season: int) -> str:
    return f"{REL}/pfr_advstats/advstats_week_{kind}_{season}.parquet"


def _prov(path: Path, url: str, raw: bytes, **extra) -> None:
    rec = {"file": str(path.relative_to(ROOT)), "source_url": url, "publisher": PUBLISHER,
           "pulled_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
           "sha256": hashlib.sha256(raw).hexdigest(), "written_by": "python -m postgame_review.pfr_adv", **extra}
    Path(str(path).rsplit(".", 1)[0] + ".provenance.json").write_text(json.dumps(rec, indent=1) + "\n")


def _summary(raw: bytes) -> dict:
    d = pd.read_parquet(io.BytesIO(raw))
    wk = sorted(int(w) for w in d.week.dropna().unique())
    return {"rows": len(d), "games": int(d.game_id.nunique()), "weeks_present": wk}


def backfill(seasons) -> list[str]:
    """Complete seasons: one fixed-name file per kind; skipped if already stored."""
    DIR.mkdir(parents=True, exist_ok=True)
    out = []
    for s in seasons:
        for k in KINDS:
            f = DIR / f"advstats_week_{k}_{s}.parquet"
            if f.exists():
                out.append(f"{f.name}: already stored"); continue
            raw = _get(_url(k, s))
            f.write_bytes(raw)
            info = _summary(raw)
            _prov(f, _url(k, s), raw, season=s, kind=k, **info)
            out.append(f"{f.name}: {info['rows']} rows, {info['games']} games")
    return out


def refresh(season: int = 2026) -> dict:
    """Current season: write a new dated file per kind only when the release's bytes changed."""
    DIR.mkdir(parents=True, exist_ok=True)
    st = {}
    tag = datetime.now(timezone.utc).strftime("%Y%m%dT%H%MZ")
    for k in KINDS:
        url = _url(k, season)
        try:
            raw = _get(url)
        except Exception as e:  # 404 before the season starts, proxy, network
            st[f"pfr_{k}"] = f"NOT REACHABLE: {url} ({type(e).__name__}: {str(e)[:60]})"; continue
        prev = newest(k, season)
        h = hashlib.sha256(raw).hexdigest()
        if prev is not None and json.loads(Path(str(prev).rsplit(".", 1)[0] + ".provenance.json").read_text()).get("sha256") == h:
            st[f"pfr_{k}"] = f"unchanged ({prev.name})"; continue
        f = DIR / f"advstats_week_{k}_{season}_pulled_{tag}.parquet"
        f.write_bytes(raw)
        info = _summary(raw)
        _prov(f, url, raw, season=season, kind=k, **info)
        st[f"pfr_{k}"] = f"new {f.name} (weeks {info['weeks_present'][0]}-{info['weeks_present'][-1]}, {info['games']} games)"
    return st


def id_map(refresh: bool = False) -> pd.DataFrame:
    """pfr_id -> gsis_id. Built from the nflverse players file; committed as a small csv."""
    f = DIR / "pfr_gsis_map.csv"
    if f.exists() and not refresh:
        return pd.read_csv(f)
    url = f"{REL}/players/players.parquet"
    raw = _get(url)
    p = pd.read_parquet(io.BytesIO(raw), columns=["gsis_id", "pfr_id", "display_name", "position"])
    p = p.dropna(subset=["gsis_id", "pfr_id"]).drop_duplicates("pfr_id").sort_values("pfr_id")
    DIR.mkdir(parents=True, exist_ok=True)
    p.to_csv(f, index=False)
    _prov(f, url, raw, rows=len(p), note="sha256 is of the full players.parquet this map was cut from")
    return p


# ---------------------------------------------------------------- loading
def newest(kind: str, season: int) -> Path | None:
    fs = sorted(DIR.glob(f"advstats_week_{kind}_{season}_pulled_*.parquet"))
    if fs:
        return fs[-1]
    f = DIR / f"advstats_week_{kind}_{season}.parquet"
    return f if f.exists() else None


def load(kind: str, season: int) -> pd.DataFrame:
    f = newest(kind, season)
    if f is None:
        return pd.DataFrame()
    d = pd.read_parquet(f)
    d = d[d.game_type == "REG"] if "game_type" in d else d
    m = id_map().set_index("pfr_id").gsis_id
    d = d.assign(gsis_id=d.pfr_player_id.map(m))
    return d


def offense_games(season: int) -> pd.DataFrame:
    """Ball-carrier rows: rushing contact yards + broken tackles (rush and rec), drops. One row per player-game."""
    r, c = load("rush", season), load("rec", season)
    if r.empty and c.empty:
        return pd.DataFrame()
    key = ["game_id", "season", "week", "team", "opponent", "pfr_player_id", "pfr_player_name", "gsis_id"]
    r = r[key + ["carries", "rushing_yards_before_contact", "rushing_yards_after_contact", "rushing_broken_tackles"]] if len(r) else pd.DataFrame(columns=key)
    c = c[key + ["receiving_broken_tackles", "receiving_drop"]] if len(c) else pd.DataFrame(columns=key)
    o = r.merge(c, on=key, how="outer")
    return o.rename(columns={"opponent": "opp", "rushing_yards_before_contact": "ybc", "rushing_yards_after_contact": "yaco",
                             "rushing_broken_tackles": "rush_brk", "receiving_broken_tackles": "rec_brk", "receiving_drop": "drops"})


def defense_games(season: int) -> pd.DataFrame:
    d = load("def", season)
    if d.empty:
        return d
    keep = {"opponent": "opp", "def_targets": "cov_tgt", "def_completions_allowed": "cov_cmp", "def_yards_allowed": "cov_yds",
            "def_receiving_td_allowed": "cov_td", "def_passer_rating_allowed": "cov_rating", "def_yards_after_catch": "cov_yac",
            "def_air_yards_completed": "cov_air", "def_ints": "ints", "def_tackles_combined": "tackles",
            "def_missed_tackles": "missed_tackles", "def_pressures": "pressures", "def_sacks": "sacks", "def_times_blitzed": "blitzes"}
    return d[["game_id", "season", "week", "team", "pfr_player_id", "pfr_player_name", "gsis_id"] + list(keep)].rename(columns=keep)


def team_defense_games(season: int) -> pd.DataFrame:
    """Per defense per game: coverage yards allowed, targets, missed tackles, tackles (summed over defenders)."""
    d = defense_games(season)
    if d.empty:
        return d
    cols = ["cov_tgt", "cov_cmp", "cov_yds", "cov_td", "cov_yac", "missed_tackles", "tackles"]
    return d.groupby(["game_id", "season", "week", "team", "opp"], as_index=False)[cols].sum()


def coverage_rows(seasons) -> list[dict]:
    rows = []
    for s in seasons:
        row = {"season": s}
        for k in KINDS:
            f = newest(k, s)
            if f is None:
                row[k] = None; continue
            d = pd.read_parquet(f, columns=["game_id", "week", "game_type"])
            d = d[d.game_type == "REG"]
            row[k] = {"file": f.name, "games": int(d.game_id.nunique()), "max_week": int(d.week.max()) if len(d) else None,
                      "games_by_week": {int(w): int(x.game_id.nunique()) for w, x in d.groupby("week")}}
        rows.append(row)
    return rows


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("backfill"); b.add_argument("--seasons", type=int, nargs="+", required=True)
    r = sub.add_parser("refresh"); r.add_argument("--season", type=int, default=2026)
    sub.add_parser("idmap")
    a = ap.parse_args(argv)
    if a.cmd == "backfill":
        print("\n".join(backfill(a.seasons)))
    elif a.cmd == "refresh":
        for k, v in refresh(a.season).items():
            print(f"{k}: {v}")
    else:
        print(f"{len(id_map(refresh=True))} pfr ids mapped")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
