import pandas as pd
import pytest

from data_ingest.odds_history import build as B

SCHED = pd.DataFrame([{"game_id": "2026_10_BUF_NYJ", "season": 2026, "week": 10, "gameday": "2026-11-15", "kickoff_utc": "2026-11-15T18:00:00Z",
                       "away_team": "BUF", "home_team": "NYJ", "away_score": 30, "home_score": 10, "spread_line": -8.5,
                       "total_line": 44.5, "home_moneyline": 330, "away_moneyline": -420, "game_type": "REG"}])


def q(book, market, sel, line, price, ts, alt=False):
    return {"game_id": "2026_10_BUF_NYJ", "book": book, "market": market, "player": None, "selection": sel, "line": line,
            "american": price, "alt": alt, "snapshot_utc": ts, "ts_kind": "capture", "source": "t", "source_ref": "t"}


def test_selection_mapping():
    assert B._sel("Buffalo Bills", "NYJ", "BUF") == "away"
    assert B._sel("NYJ", "NYJ", "BUF") == "home"
    assert B._sel("Over", "NYJ", "BUF") == "over"
    assert B._sel("Dallas Cowboys", "NYJ", "BUF") is None


def test_pregame_flag_and_features_ignore_post_kickoff():
    rows = [q("pinnacle", "spread", "home", 8.5, -110, "2026-11-12T16:00:00Z"),
            q("pinnacle", "spread", "away", -8.5, -110, "2026-11-12T16:00:00Z"),
            q("pinnacle", "spread", "home", 9.5, -105, "2026-11-15T17:50:00Z"),
            q("pinnacle", "spread", "away", -9.5, -115, "2026-11-15T17:50:00Z"),
            # in-play quote after kickoff must never become the close
            q("pinnacle", "spread", "home", 20.5, -110, "2026-11-15T19:00:00Z"),
            q("pinnacle", "spread", "away", -20.5, -110, "2026-11-15T19:00:00Z")]
    a = B.assemble(rows, SCHED)
    assert a.pregame.tolist().count(False) == 2
    oc = B.open_close(B.main_lines(a), now="2026-12-01T00:00:00Z")
    r = oc.iloc[0]
    assert r.n_snapshots == 2 and r.open_line_a == 8.5 and r.close_line_a == 9.5
    assert r.close_lag_min == pytest.approx(10.0) and bool(r.close_final)


def test_main_line_picked_from_alternates():
    ts = "2026-11-14T16:00:00Z"
    rows = [q("fanduel", "spread", "home", 8.5, -108, ts), q("fanduel", "spread", "away", -8.5, -112, ts),
            q("fanduel", "spread", "home", 3.5, 300, ts), q("fanduel", "spread", "away", -3.5, -400, ts),
            q("fanduel", "spread", "home", 14.5, -400, ts), q("fanduel", "spread", "away", -14.5, 300, ts)]
    ml = B.main_lines(B.assemble(rows, SCHED))
    assert len(ml) == 1 and ml.iloc[0].line_a == 8.5


def test_unmatched_spread_lines_not_paired():
    ts = "2026-11-14T16:00:00Z"
    rows = [q("fanduel", "spread", "home", 8.5, -110, ts), q("fanduel", "spread", "away", -9.5, -110, ts)]
    assert B.main_lines(B.assemble(rows, SCHED)).empty


def test_reported_open_excluded_from_features():
    ts = "2026-11-14T16:00:00Z"
    rows = [q("open", "total", "over", 41.5, -110, ts), q("open", "total", "under", 41.5, -110, ts)]
    a = B.assemble(rows, SCHED)
    assert set(a.ts_kind) == {"reported_open_line"}
    assert B.main_lines(a).empty


def test_unfinished_game_close_not_final():
    rows = [q("pinnacle", "total", "over", 44.5, -110, "2026-11-14T16:00:00Z"),
            q("pinnacle", "total", "under", 44.5, -110, "2026-11-14T16:00:00Z")]
    oc = B.open_close(B.main_lines(B.assemble(rows, SCHED)), now="2026-11-15T00:00:00Z")
    assert not bool(oc.iloc[0].close_final)


def test_events_shapes():
    ev = {"home_team": "New York Jets", "away_team": "Buffalo Bills", "commence_time": "2026-11-15T18:00:00Z", "bookmakers": []}
    assert list(B._events({"timestamp": "T", "data": [ev]})) == [("T", ev)]
    assert list(B._events({"meta": {}, "response": {"timestamp": "T", "data": ev}})) == [("T", ev)]
    assert list(B._events([ev])) == [(None, ev)]
    assert list(B._events(ev)) == [(None, ev)]
    assert list(B._events({"message": "error"})) == []
