"""Measure the weather dampener from completed seasons (outdoor/open roof, regular season, charted targets).

Factor for a depth band = (YPA x target share in that band | condition) / (same | calm, no freezing precip).
Wind = pbp `wind` >= 15 mph. Freezing precip = snow / sleet / freezing text, or rain at <= 34 F.

    python -m engines.matchup12.calibrate_weather            # prints and rewrites params.json["weather"]
"""
from __future__ import annotations

import json
import os

import numpy as np
import pandas as pd

from .features import PARAMS, _freezing

NV = os.path.join(os.path.dirname(__file__), "..", "..", "data/historical/nflverse")
FILES = {2021: "pbp_2021.parquet", 2022: "pbp_2022.parquet", 2023: "pbp_2023.parquet",
         2024: "play_by_play_2024.parquet", 2025: "pbp_2025.parquet"}
COLS = ["season_type", "pass_attempt", "sack", "air_yards", "receiving_yards", "complete_pass", "wind", "temp",
        "roof", "weather", "receiver_player_id"]


def measure(files=FILES) -> dict:
    fr = []
    for y, f in files.items():
        d = pd.read_parquet(os.path.join(NV, f), columns=COLS)
        fr.append(d[(d.season_type == "REG") & (d.pass_attempt == 1) & (d.sack == 0) & d.air_yards.notna()
                    & d.receiver_player_id.notna() & d.roof.isin(["outdoors", "open"])])
    d = pd.concat(fr)
    d["yds"] = np.where(d.complete_pass == 1, d.receiving_yards.fillna(0), 0)
    d["band"] = np.searchsorted([0.0, 10.0, 20.0], d.air_yards.values, side="right")
    d["freeze"] = [_freezing(w, t) for w, t in zip(d.weather, d.temp)]
    calm = d[(d.wind < 15) & ~d.freeze]

    def prod(x):
        share = x.groupby("band").size() / len(x)
        return (x.groupby("band").yds.mean() * share).reindex(range(4))

    base = prod(calm)
    out = {}
    for name, sub in (("wind", d[d.wind >= 15]), ("freeze", d[d.freeze])):
        f = (prod(sub) / base).clip(0.6, 1.25).round(3)
        out[f"{name}_by_depth"] = [float(v) for v in f.values]
        out[f"{name}_n_targets"] = int(len(sub))
    out["calm_n_targets"] = int(len(calm))
    out["wind_mph"] = 15
    out["seasons"] = sorted(files)
    return out


def main():
    m = measure()
    p = json.load(open(PARAMS)) if os.path.exists(PARAMS) else {}
    p["weather"] = m
    json.dump(p, open(PARAMS, "w"), indent=1)
    print(json.dumps(m, indent=1))


if __name__ == "__main__":
    main()
