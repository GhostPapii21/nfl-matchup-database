"""W1-15 loader discovery: newer archived NGS / Sharp / PFR pulls are found; bad provenance is rejected."""
from __future__ import annotations

import hashlib
import json
import shutil
from pathlib import Path

import pandas as pd
import pytest

from engines import source_discovery as SD

ROOT = Path(__file__).resolve().parents[2]
BASE_COMMIT = "b6ec8029d"   # origin/main this loader audit started from


def _sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def _ngs(path: Path, weeks, season=2026):
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame({"season": season, "season_type": "REG", "week": list(weeks),
                       "player_gsis_id": [f"00-{i:07d}" for i in range(len(weeks))],
                       "targets": 5, "avg_separation": 3.0, "avg_cushion": 6.0,
                       "avg_intended_air_yards": 9.0, "percent_share_of_intended_air_yards": 20.0,
                       "attempts": 30, "completions": 20})
    if path.name.endswith(".gz"):
        df.to_csv(path, index=False, compression="gzip")
    else:
        df.to_parquet(path, index=False)
    return path


def _prov(path: Path, pulled: str, sha: str | None = None):
    side = path.with_name(path.name + ".provenance.json")
    side.write_text(json.dumps({"file": path.name, "sha256": sha or _sha(path), "pulled_utc": pulled}))


@pytest.fixture
def repo(tmp_path):
    """A copy of the real NGS / Sharp / PFR archive layout, but only the files that were on main when this loader was written, so a later data refresh that lands on
    main (new dated NGS / Sharp files) cannot change what these tests start from."""
    import subprocess
    names = subprocess.run(["git", "-C", str(ROOT), "ls-tree", "-r", "--name-only", BASE_COMMIT],
                           capture_output=True, text=True, check=True).stdout.splitlines()
    keep = ("data/ngs/nflverse_ngs_raw/", "data/ngs_snapshots/", "data/historical/nflverse/charting/", "data/coverage/",
            "data/historical/nflverse/pfr_advstats/", "data_packages/sharp_advanced_2026_w1_10/")
    for rel in names:
        if rel.startswith(keep):
            dst = tmp_path / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(subprocess.run(["git", "-C", str(ROOT), "show", f"{BASE_COMMIT}:{rel}"],
                                          capture_output=True, check=True).stdout)
    return tmp_path


def test_current_main_already_has_newer_ngs_than_the_fixed_week9_file(repo):
    base = pd.read_csv(repo / SD.NGS_BASELINE["receiving"])
    assert int(base[base.season == 2026].week.max()) == 9
    got = SD.discover_ngs("receiving", repo=repo)
    assert got["latest_week"] == 13
    assert got["path"] == "data/historical/nflverse/charting/ngs_receiving_pulled_20261210T0509Z.parquet"
    assert got["provenance"] == "VERIFIED"
    assert SD.discover_ngs("passing", repo=repo)["latest_week"] == 13


def test_new_w15_ngs_files_are_discovered_wherever_a_refresh_lands(repo):
    a = _ngs(repo / "data/ngs/nflverse_ngs_raw/ngs_receiving_pulled_20261224T0100Z.parquet", range(1, 16))
    _prov(a, "2026-12-24T01:00:00+00:00")
    assert SD.ngs_path("receiving", repo=repo) == "data/ngs/nflverse_ngs_raw/ngs_receiving_pulled_20261224T0100Z.parquet"
    b = _ngs(repo / "data/ngs_snapshots/ngs_passing_2026-12-24_0100ET.parquet", range(1, 16))
    assert SD.discover_ngs("passing", repo=repo)["latest_week"] == 15 and SD.ngs_path("passing", repo=repo).endswith(b.name)
    c = _ngs(repo / "data/historical/nflverse/charting/ngs_rushing_pulled_20261224T0100Z.parquet", range(1, 16))
    _prov(c, "2026-12-24T01:00:00+00:00")
    assert SD.discover_ngs("rushing", repo=repo)["latest_week"] == 15


def test_in_place_refresh_of_the_fixed_file_is_still_used(repo):
    _ngs(repo / SD.NGS_BASELINE["receiving"], range(1, 16))
    assert SD.ngs_path("receiving", repo=repo) == SD.NGS_BASELINE["receiving"]


def test_tampered_file_is_rejected_not_used(repo):
    bad = _ngs(repo / "data/ngs/nflverse_ngs_raw/ngs_receiving_pulled_20261224T0200Z.parquet", range(1, 16))
    _prov(bad, "2026-12-24T02:00:00+00:00", sha="0" * 64)
    got = SD.discover_ngs("receiving", repo=repo)
    assert got["latest_week"] == 13 and not got["path"].endswith("20261224T0200Z.parquet")
    assert {"path": "data/ngs/nflverse_ngs_raw/ngs_receiving_pulled_20261224T0200Z.parquet",
            "reason": "PROVENANCE_HASH_MISMATCH"} in got["rejected"]


def test_as_of_keeps_only_pulls_made_before_it(repo):
    late = _ngs(repo / "data/ngs/nflverse_ngs_raw/ngs_receiving_pulled_20261224T0200Z.parquet", range(1, 16))
    _prov(late, "2026-12-24T02:00:00+00:00")
    assert SD.discover_ngs("receiving", repo=repo)["latest_week"] == 15
    earlier = SD.discover_ngs("receiving", repo=repo, as_of="2026-12-20T00:00:00+00:00")
    assert earlier["latest_week"] == 13
    assert any(r["reason"] == "PULLED_AFTER_AS_OF" for r in earlier["rejected"])


def test_missing_ngs_reports_missing_and_falls_back_to_legacy_name(tmp_path):
    assert SD.discover_ngs("receiving", repo=tmp_path)["status"] == "MISSING"
    assert SD.ngs_path("receiving", repo=tmp_path) == SD.NGS_BASELINE["receiving"]


def test_sharp_coverage_newer_snapshot_is_discovered(repo):
    assert SD.sharp_coverage_path(repo=repo) == SD.SHARP_BASELINE
    src = pd.read_csv(repo / SD.SHARP_BASELINE)
    new = src.copy()
    new["pulled_utc"] = "2026-12-23T12:00:00+00:00"
    new["source_updated"] = "December 22"
    new.to_csv(repo / "data/coverage/sharp_coverage_2026_pulled_20261223T1200Z.csv", index=False)
    got = SD.discover_sharp_coverage(repo=repo)
    assert got["path"] == "data/coverage/sharp_coverage_2026_pulled_20261223T1200Z.csv"
    assert got["source_updated"] == "December 22"
    assert SD.discover_sharp_coverage(repo=repo, as_of="2026-12-10T00:00:00+00:00")["path"] == SD.SHARP_BASELINE


def test_sharp_advanced_newest_week_package_is_discovered(repo):
    assert SD.sharp_advanced_path(repo=repo) == SD.SHARP_ADV_BASELINE
    dst = repo / "data_packages/sharp_advanced_2026_w1_15"
    shutil.copytree(repo / "data_packages/sharp_advanced_2026_w1_10", dst)
    assert SD.sharp_advanced_path(repo=repo) == "data_packages/sharp_advanced_2026_w1_15/team_games.jsonl"
    assert SD.discover_sharp_advanced(repo=repo)["through_week"] == 15


def test_pfr_newest_dated_pull_is_discovered_and_verified(repo):
    got = SD.discover_pfr("def", repo=repo)
    assert got["path"].endswith("advstats_week_def_2026_pulled_20261223T1756Z.parquet")
    assert got["latest_week"] == 15 and got["provenance"] == "VERIFIED"
    from postgame_review import pfr_adv
    assert pfr_adv.newest("def", 2026).name == Path(got["path"]).name


def test_bias_repair_replay_reads_registered_current_inputs():
    from engines import input_manifest as IM
    from engines.sim_v7 import bias_repair as B
    assert B.PBP_2026_REPLAY == IM.registered("pbp_2026")
    assert B.ROSTERS[2026] == IM.registered("roster_2026")
    pbp = pd.read_parquet(ROOT / B.PBP_2026_REPLAY, columns=["week", "season_type"])
    assert int(pbp[pbp.season_type == "REG"].week.max()) >= 15


def test_sim_v7_ngs_readers_use_discovery(monkeypatch):
    from engines.sim_v7 import advanced_sources as A, coverage_alloc as CA
    assert CA.ngs_recv_file() == SD.ngs_path("receiving")
    base = pd.read_csv(ROOT / SD.NGS_BASELINE["receiving"])
    assert int(CA.load_ngs_receiving().query("season == 2026").week.max()) >= int(base[base.season == 2026].week.max())
    monkeypatch.setattr(SD, "ngs_path", lambda kind, **kw: SD.NGS_BASELINE[kind])
    CA._load_ngs_receiving.cache_clear()
    forced = pd.read_csv(ROOT / SD.NGS_BASELINE["receiving"])
    assert int(CA.load_ngs_receiving().query("season == 2026").week.max()) == int(forced[forced.season == 2026].week.max())
    CA._load_ngs_receiving.cache_clear()


def test_sharp_public_scouting_newer_dated_snapshot_is_discovered(repo):
    assert SD.sharp_public_path(repo=repo) == SD.SHARP_PUBLIC_BASELINE
    doc = json.loads((repo / SD.SHARP_PUBLIC_BASELINE).read_text())
    doc["retrieved_utc"] = "2026-12-24T04:31:10+00:00"
    (repo / "data/coverage/sharp_public_team_scouting_2026_pulled_20261224T0431Z.json").write_text(json.dumps(doc))
    assert SD.sharp_public_path(repo=repo) == "data/coverage/sharp_public_team_scouting_2026_pulled_20261224T0431Z.json"
    assert SD.discover_sharp_public(repo=repo, as_of="2026-12-01T00:00:00+00:00")["path"] == SD.SHARP_PUBLIC_BASELINE
