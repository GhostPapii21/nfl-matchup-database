from __future__ import annotations

import gzip
import json
from pathlib import Path

import pandas as pd
import pytest

from tools.export_defensive_heatmaps import NFL_TEAMS, POSITIONS, build, select_defense_rows
from engines.spatial.zones import ZONES


def _profile_fixture(root: Path, teams=None):
    root.mkdir()
    rows = []
    for team in teams or ["KC"]:
        for pos in POSITIONS:
            rows.append({
                "defteam": team, "window": "season", "split": "all", "split_value": "all",
                "rec_pos": pos, "zone_name": "L0", "att": 2, "cmp": 1, "yds": 20.0,
                "air": 12.0, "yac": 8.0, "td": 0, "expl": 1, "epa": .4, "games": 1,
                "cmp_pct": .5, "ypa": 10.0, "epa_per_att": .2, "expl_rate": .5,
                "adj_cmp_per_tgt_shrunk": 0.0, "adj_yds_per_tgt_shrunk": .1,
                "adj_epa_per_tgt_shrunk": 0.0,
            })
    pd.DataFrame(rows).to_csv(root / "def_zone.csv.gz", index=False, compression="gzip")
    (root / "coverage_manifest.json").write_text(json.dumps({"season": 2026, "cutoff": "2026-12-01"}))


def test_select_preserves_missing_zone_cells_and_known_unknown_taxonomy(tmp_path):
    _profile_fixture(tmp_path / "profiles")
    selected = select_defense_rows(tmp_path / "profiles", "season")
    assert set(selected.zone_name) == {"L0"}
    assert len(selected) == 3
    assert len(ZONES[:-1]) == 12 and ZONES[-1] == "UNK"


def test_build_is_fail_closed_for_incomplete_team_coverage_and_overwrite(tmp_path):
    src, out = tmp_path / "profiles", tmp_path / "out"
    _profile_fixture(src)
    with pytest.raises(ValueError, match="team coverage mismatch"):
        build(src, out)
    assert not out.exists()
    # The non-league test path exercises serialization without relaxing the CLI's 32-team gate.
    m = build(src, out, require_32=False)
    assert m["team_count"] == 1
    assert len(list((out / "heatmaps").glob("*.svg"))) == 1
    assert len(m["outputs"]) == 3
    with gzip.open(out / "defense_zones_season.json.gz", "rt") as f:
        rows = json.load(f)
    assert len(rows) == 3
    with pytest.raises(FileExistsError):
        build(src, out, require_32=False)
