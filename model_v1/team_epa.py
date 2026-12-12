"""Team-game EPA table from nflverse play-by-play: python -m model_v1.team_epa [--pbp-dir /tmp/nflpbp]

Raw play-by-play is NOT copied into the repo (about 20 MB a season). Seasons already in data/historical/nflverse are
read in place; the others are downloaded from the public nflverse-data release
(https://github.com/nflverse/nflverse-data/releases/tag/pbp, CC-BY 4.0) into --pbp-dir. Output, with file hashes:
  data/model_v1/features/team_game_epa.csv   one row per game x offense
  data/model_v1/features/qb_game_epa.csv     one row per game x passer (dropbacks, EPA)
  data/model_v1/features/team_epa_provenance.json
"""
from __future__ import annotations

import argparse
import glob
import hashlib
import json
import os
import urllib.request
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
NV = ROOT / "data/historical/nflverse"
OUT = ROOT / "data/model_v1/features"
URL = "https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_{y}.parquet"
LOCAL = {2018: "pbp_2018.parquet", 2020: "pbp_2020.parquet", 2022: "pbp_2022.parquet", 2024: "play_by_play_2024.parquet"}
COLS = ["game_id", "season", "season_type", "week", "posteam", "defteam", "epa", "pass", "rush", "qb_dropback",
        "passer_player_id", "success", "play_type"]


def sources(pbp_dir: str, seasons=range(2015, 2027)) -> dict[int, str]:
    out = {}
    for y in seasons:
        if y in LOCAL:
            out[y] = str(NV / LOCAL[y])
        elif y == 2026:
            out[y] = max(glob.glob(str(NV / "pbp_2026_w1_*_pulled_*.parquet")), key=os.path.getsize)
        else:
            f = Path(pbp_dir) / f"play_by_play_{y}.parquet"
            if not f.exists():
                f.parent.mkdir(parents=True, exist_ok=True)
                urllib.request.urlretrieve(URL.format(y=y), f)
            out[y] = str(f)
    return out


def sha(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()[:16]


def build(pbp_dir: str = "/tmp/nflpbp"):
    src = sources(pbp_dir)
    teams, qbs = [], []
    for y, f in sorted(src.items()):
        p = pd.read_parquet(f, columns=COLS)
        p = p[p.play_type.isin(["pass", "run"]) & p.epa.notna() & p.posteam.notna()]
        g = p.groupby(["game_id", "season", "week", "posteam", "defteam"]).agg(
            plays=("epa", "size"), epa=("epa", "sum"), success=("success", "mean"),
            pass_plays=("pass", "sum"), pass_epa=("epa", lambda s: s[p.loc[s.index, "pass"] == 1].sum())).reset_index()
        teams.append(g)
        d = p[(p.qb_dropback == 1) & p.passer_player_id.notna()]
        qbs.append(d.groupby(["game_id", "season", "week", "posteam", "passer_player_id"]).agg(
            dropbacks=("epa", "size"), epa=("epa", "sum")).reset_index())
        print(y, len(g), "team-games")
    OUT.mkdir(parents=True, exist_ok=True)
    pd.concat(teams).to_csv(OUT / "team_game_epa.csv", index=False)
    pd.concat(qbs).to_csv(OUT / "qb_game_epa.csv", index=False)
    prov = {str(y): {"path": f if str(ROOT) not in f else os.path.relpath(f, ROOT),
                     "url": URL.format(y=y) if y not in LOCAL and y != 2026 else None, "sha256_16": sha(f)}
            for y, f in src.items()}
    (OUT / "team_epa_provenance.json").write_text(json.dumps(prov, indent=2))


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--pbp-dir", default="/tmp/nflpbp")
    build(a.parse_args().pbp_dir)
