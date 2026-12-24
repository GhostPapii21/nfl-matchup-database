"""Weekly feed archive: dated, never overwritten, free hosts only."""
import gzip
import json
from datetime import datetime, timedelta, timezone

import pytest

from tools import weekly_snapshot_archive as A

NOW = datetime(2026, 12, 23, 22, 0, tzinfo=timezone.utc)


def run(tmp_path, feeds, body=b"one", now=NOW, **kw):
    return A.archive(2026, 16, feeds=feeds, root=tmp_path, fetcher=lambda u: (200, body, "yesterday"), now=now, **kw)


def test_new_bytes_add_a_file_and_same_bytes_do_not(tmp_path):
    a = run(tmp_path, ["nflverse_injuries"])[0]
    b = run(tmp_path, ["nflverse_injuries"], now=NOW + timedelta(hours=1))[0]
    c = run(tmp_path, ["nflverse_injuries"], b"two", NOW + timedelta(hours=2))[0]
    assert a["stored"] and not b["stored"] and b["unchanged_since"] == a["fetched_utc"] and c["stored"]
    files = sorted(tmp_path.rglob("*.gz"))
    assert [gzip.decompress(f.read_bytes()) for f in files] == [b"one", b"two"]
    assert a["fetched_et"].endswith("-05:00") and len((tmp_path / "manifest.jsonl").read_text().splitlines()) == 3


def test_existing_file_is_never_overwritten(tmp_path):
    a = run(tmp_path, ["nflverse_injuries"])[0]
    (tmp_path / a["path"]).write_bytes(b"keep")
    (tmp_path / "manifest.jsonl").unlink()
    assert run(tmp_path, ["nflverse_injuries"])[0]["status"] == "FAILED"
    assert (tmp_path / a["path"]).read_bytes() == b"keep"


def test_restricted_feeds_stay_private(tmp_path):
    for r in run(tmp_path, ["nfl_injuries", "sharp_coverage", "sumer_offense_personnel", "espn_injuries"]):
        assert r["path"].startswith("_private/") and r["redistributable"] is False
    assert "data/weekly_snapshots/_private/" in (A.REPO / ".gitignore").read_text()


@pytest.mark.parametrize("url", ["https://api.the-odds-api.com/v4/x", "http://www.nfl.com/x", "https://www.nfl.com.evil.io/", "https://a@www.nfl.com/", "https://www.nfl.com:8443/"])
def test_other_hosts_are_refused(url):
    with pytest.raises(ValueError):
        A.allowed(url)


def test_failure_is_logged_not_hidden(tmp_path):
    def down(url):
        raise OSError("down")
    r = A.archive(2026, 16, feeds=["sharp_coverage", "espn_win_rates"], root=tmp_path, fetcher=down, now=NOW)
    assert [x["status"] for x in r] == ["FAILED", "URL_NOT_CONFIGURED"] and not list(tmp_path.rglob("*.gz"))


def test_lines_keep_only_approved_books_and_their_clocks(tmp_path):
    p = tmp_path / "pregame/packets/2026_16_HOU_PHI"
    p.mkdir(parents=True)
    books = {b: {"line": 7, "last_update": "t"} for b in ("fanduel", "draftkings", "pinnacle", "betmgm", "bovada", "bet365", "consensus")}
    (p / "packet.json").write_text(json.dumps({"game": {"game_id": "2026_16_HOU_PHI"}, "weather": {"temp": 58},
                                               "books": {"retrieved_utc": "r", "markets": {"spread": {"sides": ["PHI", "HOU"], "books": books}}}}))
    d = json.loads(A.local_extract("book_lines", 2026, 16, tmp_path))["2026_16_HOU_PHI"]
    assert set(d["markets"]["spread"]["books"]) == set(A.BOOKS) and d["markets"]["spread"]["books"]["fanduel"]["last_update"] == "t"
    assert json.loads(A.local_extract("weather", 2026, 16, tmp_path)) == {"2026_16_HOU_PHI": {"temp": 58}}
