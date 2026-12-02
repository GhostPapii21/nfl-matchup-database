"""Export 32-team zone-defense tables and season heatmaps from spatial profiles.

The source profiles are built by ``engines.spatial.profiles``. Heatmaps use only
observed target zones and leave unobserved cells blank; they do not assign
coverage responsibility or infer receiver routes.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import json
import os
from html import escape
from pathlib import Path

import pandas as pd

from engines.spatial.zones import ZONES

NFL_TEAMS = {
    "ARI", "ATL", "BAL", "BUF", "CAR", "CHI", "CIN", "CLE", "DAL", "DEN", "DET", "GB",
    "HOU", "IND", "JAX", "KC", "LAC", "LA", "LV", "MIA", "MIN", "NE", "NO", "NYG",
    "NYJ", "PHI", "PIT", "SEA", "SF", "TB", "TEN", "WAS",
}
POSITIONS = ("WR", "TE", "RB")
WINDOWS = ("L5", "L10", "season")
VALUE_COLUMNS = (
    "att", "cmp", "yds", "air", "yac", "td", "expl", "epa", "games", "cmp_pct", "ypa",
    "epa_per_att", "expl_rate", "adj_cmp_per_tgt_shrunk", "adj_yds_per_tgt_shrunk",
    "adj_epa_per_tgt_shrunk",
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def select_defense_rows(profiles: Path, window: str) -> pd.DataFrame:
    if window not in WINDOWS:
        raise ValueError(f"window must be one of {WINDOWS}")
    path = profiles / "def_zone.csv.gz"
    d = pd.read_csv(path)
    required = {"defteam", "window", "split", "split_value", "rec_pos", "zone_name", *VALUE_COLUMNS}
    missing = sorted(required - set(d.columns))
    if missing:
        raise ValueError(f"def_zone.csv.gz missing required columns: {missing}")
    d = d[(d.window == window) & (d.split == "all") & (d.split_value == "all") &
          d.rec_pos.isin(POSITIONS) & d.zone_name.isin(ZONES)].copy()
    d = d[["defteam", "window", "rec_pos", "zone_name", *VALUE_COLUMNS]]
    if d.duplicated(["defteam", "window", "rec_pos", "zone_name"]).any():
        raise ValueError("duplicate team/window/position/zone rows")
    zones = set(ZONES)
    invalid = sorted(set(d.zone_name.dropna().astype(str)) - zones)
    if invalid:
        raise ValueError(f"unknown zone labels: {invalid}")
    return d.sort_values(["defteam", "rec_pos", "zone_name"], kind="stable").reset_index(drop=True)


def _heatmap(frame: pd.DataFrame, team: str, path: Path, window: str) -> None:
    known_zones = list(ZONES[:-1])
    vals = frame[frame.defteam == team]
    cell_values = vals[vals.zone_name.isin(known_zones)].adj_yds_per_tgt_shrunk.dropna()
    limit = float(max(abs(cell_values.min()), abs(cell_values.max()), 0.25)) if len(cell_values) else 0.25
    cell_w, cell_h, left, top, row_gap = 82, 68, 80, 96, 17
    width, height = left + cell_w * len(known_zones) + 24, top + 3 * (cell_h + row_gap) + 42

    def color(value):
        if pd.isna(value):
            return "#e5e7eb"
        x = max(-1.0, min(1.0, float(value) / limit))
        neutral = (247, 247, 247)
        target = (178, 24, 43) if x >= 0 else (33, 102, 172)
        t = abs(x)
        rgb = tuple(round(neutral[i] * (1 - t) + target[i] * t) for i in range(3))
        return "#%02x%02x%02x" % rgb

    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             '<rect width="100%" height="100%" fill="white"/>',
             f'<text x="{width/2}" y="24" text-anchor="middle" font-family="sans-serif" font-size="17">'
             f'{escape(team)} defense | {escape(window)} | adjusted yards/target residual</text>',
             f'<text x="{width/2}" y="48" text-anchor="middle" font-family="sans-serif" font-size="12">'
             'Positive = more yards allowed than expected; blank = no observed cell</text>']
    for j, zone in enumerate(known_zones):
        x = left + j * cell_w + cell_w / 2
        parts.append(f'<text x="{x}" y="79" text-anchor="middle" font-family="sans-serif" font-size="11">{escape(zone)}</text>')
    for r, pos in enumerate(POSITIONS):
        y = top + r * (cell_h + row_gap)
        parts.append(f'<text x="{left-14}" y="{y+cell_h/2+5}" text-anchor="end" font-family="sans-serif" font-size="14">{pos}</text>')
        p = vals[vals.rec_pos == pos].set_index("zone_name")
        for j, zone in enumerate(known_zones):
            x = left + j * cell_w
            row = p.loc[zone] if zone in p.index else None
            value = row["adj_yds_per_tgt_shrunk"] if row is not None else None
            att = row["att"] if row is not None else None
            parts.append(f'<rect x="{x}" y="{y}" width="{cell_w-2}" height="{cell_h}" fill="{color(value)}" stroke="#777" stroke-width="0.6"/>')
            if value is not None and pd.notna(value) and pd.notna(att):
                parts.append(f'<text x="{x+cell_w/2-1}" y="{y+29}" text-anchor="middle" font-family="sans-serif" font-size="12">{float(value):+.2f}</text>')
                parts.append(f'<text x="{x+cell_w/2-1}" y="{y+47}" text-anchor="middle" font-family="sans-serif" font-size="10">n={int(att)}</text>')
    parts.extend([f'<text x="{width/2}" y="{height-8}" text-anchor="middle" font-family="sans-serif" font-size="11">Offense-relative target zone (side × air-yard band)</text>', '</svg>'])
    path.write_text("\n".join(parts), encoding="utf-8")


def build(profiles: Path, out: Path, window: str = "season", require_32: bool = True) -> dict:
    if out.exists():
        raise FileExistsError(f"refusing to overwrite output folder: {out}")
    man_path = profiles / "coverage_manifest.json"
    source_path = profiles / "def_zone.csv.gz"
    if not man_path.exists() or not source_path.exists():
        raise FileNotFoundError("profiles directory requires coverage_manifest.json and def_zone.csv.gz")
    source_manifest = json.loads(man_path.read_text())
    d = select_defense_rows(profiles, window)
    teams = set(d.defteam.dropna().astype(str))
    if require_32 and teams != NFL_TEAMS:
        raise ValueError(f"team coverage mismatch; missing={sorted(NFL_TEAMS-teams)}, unexpected={sorted(teams-NFL_TEAMS)}")
    if not teams:
        raise ValueError("no teams found in requested window")

    out.mkdir(parents=True, exist_ok=False)
    heat_dir = out / "heatmaps"
    heat_dir.mkdir()
    csv_path = out / f"defense_zones_{window}.csv"
    json_path = out / f"defense_zones_{window}.json.gz"
    d.to_csv(csv_path, index=False, quoting=csv.QUOTE_MINIMAL)
    with gzip.open(json_path, "wt", encoding="utf-8") as f:
        safe = d.astype(object).where(pd.notna(d), None)
        json.dump(safe.to_dict(orient="records"), f, allow_nan=False, separators=(",", ":"))
    for team in sorted(teams):
        _heatmap(d, team, heat_dir / f"{team}_{window}.svg", window)

    result = {
        "schema": "sim-v7-defense-zone-export/1",
        "season": source_manifest.get("season"),
        "cutoff_exclusive": source_manifest.get("cutoff"),
        "window": window,
        "teams": sorted(teams),
        "team_count": len(teams),
        "positions": list(POSITIONS),
        "zones": list(ZONES),
        "known_zones": list(ZONES[:-1]),
        "row_count": int(len(d)),
        "source_profile": {"path": str(source_path), "sha256": sha256(source_path)},
        "input_provenance": source_manifest,
        "interpretation": {
            "heatmap_metric": "adj_yds_per_tgt_shrunk",
            "positive_heatmap_value": "defense allowed more receiving yards per target than adjusted expectation",
            "zone_semantics": "target endpoint by throw side and air-yard band; not route path, alignment, catch location, or individual assignment",
            "missingness": "unobserved zone/position cells are omitted from tables and blank in heatmaps; they are not imputed as zero",
            "explosive_play_definition": "completed reception of at least 20 yards, inherited from engines.spatial.charting",
        },
        "outputs": {},
    }
    outputs = [csv_path, json_path, *sorted(heat_dir.glob("*.svg"))]
    for p in outputs:
        result["outputs"][str(p.relative_to(out))] = {"sha256": sha256(p), "bytes": p.stat().st_size}
    (out / "manifest.json").write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    return result


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--profiles", type=Path, required=True, help="output folder from engines.spatial.profiles")
    ap.add_argument("--out", type=Path, required=True, help="new immutable output folder")
    ap.add_argument("--window", choices=WINDOWS, default="season")
    a = ap.parse_args(argv)
    print(json.dumps(build(a.profiles, a.out, a.window), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
