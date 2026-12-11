import hashlib
import json
from pathlib import Path

import pandas as pd

from engines.spatial import data, profiles


def test_current_spatial_inputs_are_latest_archived_week13_snapshots():
    expected = {
        data.PBP_FILES[2025]: "pbp_2025.parquet",
        data.PBP_FILES[2026]: "pbp_2026_w1_13_pulled_20261208T1827ET.parquet",
        data.FTN_FILES[2026]: "ftn_charting_2026_pulled_20261210T0428Z.parquet",
        data.SNAPS[2026]: "snaps_2026_pulled_20261208T1550Z.parquet",
        data.ROSTER_2026: "roster_weekly_2026_pulled_20261210T0428Z.parquet",
        data.NGS_REC: "ngs_receiving_pulled_20261210T0509Z.parquet",
        profiles.NGS_PASS: "ngs_passing_pulled_20261210T0509Z.parquet",
    }
    manifest = {row["file"]: row for row in json.loads(Path(data.REPO, "engines/spatial/DATA_MANIFEST.json").read_text())}
    for rel, basename in expected.items():
        assert rel.endswith(basename)
        path = Path(data.REPO, rel)
        assert path.is_file()
        assert hashlib.sha256(path.read_bytes()).hexdigest() == manifest[rel]["sha256"]


def test_current_pbp_is_through_week13_and_within_exclusive_cutoff():
    path = Path(data.REPO, data.PBP_FILES[2026])
    metadata = json.loads(path.with_suffix(".provenance.json").read_text())
    columns = list(dict.fromkeys(["season", "week", "game_id", "game_date", *data.COLS]))
    frame = pd.read_parquet(path, columns=columns)
    assert set(data.COLS).issubset(frame.columns)
    season = frame[frame.season == 2026]
    assert set(season.week.unique()) == set(range(1, 14))
    assert season.game_id.nunique() == metadata["games"] == 193
    assert str(season.game_date.max()) == metadata["max_game_date"] == "2026-12-07"
    assert season.game_date.astype(str).max() < "2026-12-10"


def test_current_ngs_aggregates_are_week13_only_and_keep_supported_fields():
    rec = pd.read_parquet(Path(data.REPO, data.NGS_REC))
    pas = pd.read_parquet(Path(data.REPO, profiles.NGS_PASS))
    rec = rec[(rec.season == 2026) & (rec.season_type == "REG") & (rec.week > 0)]
    pas = pas[(pas.season == 2026) & (pas.season_type == "REG") & (pas.week > 0)]
    assert set(rec.week.unique()) == set(range(1, 14))
    assert set(pas.week.unique()) == set(range(1, 14))
    assert {"avg_separation", "avg_cushion", "avg_intended_air_yards", "avg_yac_above_expectation"} <= set(rec.columns)
    assert {"avg_time_to_throw", "completion_percentage_above_expectation", "aggressiveness"} <= set(pas.columns)


def test_generated_bundle_has_all_defenses_fresh_ngs_and_explicit_unknowns():
    path = Path(data.REPO, "research/pr207_current_data_2026-12-10/spatial/coverage_manifest.json")
    manifest = json.loads(path.read_text())
    assert manifest["defenses"] == 32
    assert manifest["source_checksums_sha256"][data.PBP_FILES[2025]] == data.sha256(Path(data.REPO, data.PBP_FILES[2025]))
    for rel in (data.NGS_REC, profiles.NGS_PASS):
        meta = manifest["source_metadata"][rel]
        assert meta["freshness"] == "fresh"
        assert meta["retrieved_utc"]
        assert meta["sha256"] == manifest["source_checksums_sha256"][rel]
    assert manifest["source_metadata"][data.PBP_FILES[2025]]["freshness"] == "historical_complete"
    # Profile availability remains measured/unknown rather than proxy-filled.
    assert manifest["2026"]["pressure_measured_share"] == 0
    assert manifest["2026"]["coverage_charted_share"] == 0
    assert manifest["2026"]["targeted_route_charted_share"] == 0
