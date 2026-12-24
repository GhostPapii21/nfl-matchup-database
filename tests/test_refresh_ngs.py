"""The committed NGS files match their provenance, cover Weeks 1-15, and never turn a missing player into a zero."""
import pandas as pd
import pytest

from tools import refresh_ngs as R


def season(kind):
    d = pd.read_csv(R.ROOT / R.RAW / f"ngs_{kind}.csv.gz", low_memory=False)
    return d[(d.season == R.SEASON) & (d.week > 0)]


def test_committed_files_match_their_provenance_and_coverage_table():
    assert R.verify() == []


@pytest.mark.parametrize("kind,positions", [("receiving", {"WR", "TE"}), ("rushing", {"RB"}), ("passing", {"QB"})])
def test_weeks_1_to_15_for_all_teams_without_duplicates_or_filler(kind, positions):
    d = season(kind)
    volume, threshold = R.VOLUME[kind]
    assert set(range(1, 16)) <= set(d.week)
    assert d.team_abbr.nunique() == 32 and set(d.player_position) == positions
    assert not d.duplicated(R.KEY).any()
    assert d[volume].min() >= threshold


def test_dated_parquet_holds_the_same_rows_as_the_csv_the_engines_read():
    for kind in R.KINDS:
        newest = sorted((R.ROOT / R.CHARTING).glob(f"ngs_{kind}_pulled_*.parquet"))[-1]
        a = pd.read_parquet(newest)
        b = pd.read_csv(R.ROOT / R.RAW / f"ngs_{kind}.csv.gz", low_memory=False)
        pd.testing.assert_frame_equal(a, b, check_dtype=False, rtol=1e-6)


def test_chart_index_has_every_listed_chart_and_no_images():
    c = pd.read_csv(R.ROOT / R.INDEX)
    assert not c.duplicated("image_name").any() and not c.duplicated(["chart_type", "week", "esb_id"]).any()
    assert c.team_abbr.notna().all() and c.player_gsis_id.notna().all()
    assert c.groupby("team_abbr").ngs_team_id.nunique().max() == 1
    folder = (R.ROOT / R.INDEX).parent
    assert not [p for p in folder.iterdir() if p.suffix.lower() in {".jpeg", ".jpg", ".png"}]


def plays():
    base = {"week": 1, "posteam": "MIN", "two_point_attempt": 0, "pass_attempt": 1, "sack": 0, "rush_attempt": 0,
            "receiver_player_id": "a", "receiving_yards": 10, "rusher_player_id": None, "rushing_yards": None}
    return pd.DataFrame([dict(base, play_id=i) for i in range(5)])


def weekly(**change):
    row = {"season": R.SEASON, "season_type": "REG", "week": 1, "player_gsis_id": "a", "team_abbr": "MIN", "targets": 5, "yards": 50}
    return pd.DataFrame([dict(row, **change)])


def test_a_bad_download_is_refused():
    old = weekly()
    with pytest.raises(SystemExit, match="duplicate"):
        R.check_stats("receiving", pd.concat([old, old]), old, plays(), 1)
    with pytest.raises(SystemExit, match="columns changed"):
        R.check_stats("receiving", old.drop(columns="yards"), old, plays(), 1)
    with pytest.raises(SystemExit, match="weeks"):
        R.check_stats("receiving", old, old, plays(), 2)


def test_an_unmatched_chart_keeps_blanks_instead_of_a_guess():
    card = {"season": R.SEASON, "seasonType": "REG", "week": 1, "type": "route", "teamId": "3000", "playerName": "A", "position": "WR",
            "esbId": "ZZZ", "gameId": 1, "receptions": 5, "receivingYards": 50, "touchdowns": 0, "imageName": "x.jpeg", "largeImg": "//h/x.jpeg"}
    roster = pd.DataFrame({"esb_id": ["AAA"], "gsis_id": ["a"]})
    row = R.index_rows([card], roster, plays()).iloc[0]
    assert pd.isna(row.team_abbr) and pd.isna(row.pbp_yards) and pd.isna(row.carries)
    row = R.index_rows([dict(card, esbId="AAA")], roster, plays()).iloc[0]
    assert (row.team_abbr, row.yards, row.pbp_yards) == ("MIN", 50, 50)
