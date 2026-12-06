"""Tests for the 2026 game-line history builder and the files it wrote."""
from pathlib import Path

import pandas as pd
import pytest

from data.odds_history.game_lines import build as b

HERE = Path(__file__).resolve().parent


# ------------------------------------------------------------------ units
def test_team_code_and_side():
    assert b.team_code("New Orleans Saints") == "NO"
    assert b.team_code("NO") == "NO"
    assert b.team_code("Los Angeles Rams") == "LA"
    assert b.side_of("Kansas City Chiefs", home="KC", away="ARI") == "home"
    assert b.side_of("ARI", home="KC", away="ARI") == "away"
    assert b.side_of("Over", home="KC", away="ARI") == "over"
    assert b.side_of("Dallas Cowboys", home="KC", away="ARI") is None


def _q(**kw):
    base = dict(game_id="g", captured_utc="2026-11-30T00:00:00Z", time_basis="capture", source="direct",
                book="pinnacle")
    return base | kw


def test_pairs_picks_lowest_overround_as_main_line():
    rows = [
        _q(market="spread", side="home", line=-3.0, american=-105),   # main: -105 / -105
        _q(market="spread", side="away", line=3.0, american=-105),
        _q(market="spread", side="home", line=-7.5, american=+230),   # alternate: wider margin
        _q(market="spread", side="away", line=7.5, american=-320),
        _q(market="spread", side="home", line=-2.5, american=-125),   # does not pair with +3 or +7.5
    ]
    p = b._pairs(pd.DataFrame(rows))
    assert len(p) == 1
    r = p.iloc[0]
    assert (r.line, r.price_a, r.price_b, r.main_rule) == (-3.0, -105, -105, "min_overround")


def test_pairs_totals_need_matching_lines():
    rows = [_q(market="total", side="over", line=44.5, american=-110),
            _q(market="total", side="under", line=45.5, american=-110)]
    assert b._pairs(pd.DataFrame(rows)).empty


def test_open_close_uses_only_pregame_and_skips_reported_open():
    pairs = pd.DataFrame([
        dict(game_id="g", book="pinnacle", market="spread", captured_utc=t, mins_to_kick=m, pregame=m > 0,
             time_basis=tb, line=l, price_a=-105, price_b=-105, overround=0.024, fair_a_mult=0.5,
             fair_a_power=0.5, source="direct", main_rule="single")
        for t, m, tb, l in [("2026-11-25T00:00:00Z", 6000, "reported_open", -1.0),
                            ("2026-11-26T00:00:00Z", 5000, "capture", -2.0),
                            ("2026-11-30T17:00:00Z", 60, "capture", -3.0),
                            ("2026-11-30T19:00:00Z", -60, "capture", -4.0)]])   # after kickoff: excluded
    oc = b.open_close(pairs).iloc[0]
    assert (oc.open_line, oc.close_line, oc.n_snapshots) == (-2.0, -3.0, 2)


# ------------------------------------------------------------------ built files
built = pytest.mark.skipif(not (HERE / "open_close.csv").exists(), reason="run build.py first")


@built
def test_no_close_after_kickoff_and_open_not_after_close():
    oc = pd.read_csv(HERE / "open_close.csv")
    assert (oc.close_mins_to_kick > 0).all()
    assert (oc.open_mins_to_kick >= oc.close_mins_to_kick).all()


@built
def test_pinnacle_main_lines_look_like_main_lines():
    oc = pd.read_csv(HERE / "open_close.csv")
    pin = oc[(oc.book == "pinnacle") & (oc.market != "moneyline")]
    assert len(pin) > 100
    assert pin.close_overround.between(0.0, 0.045).all()   # main lines run 2.2-4.0%; alternates run higher


@built
def test_pinnacle_close_agrees_with_nflverse_on_average():
    g = pd.read_csv(HERE / "games.csv").dropna(subset=["pin_spread_close_line", "nflverse_spread_line"])
    gap = g.pin_spread_close_line + g.nflverse_spread_line      # nflverse: positive = home favoured
    assert abs(gap.mean()) < 0.5
    assert (gap.abs() <= 1.5).mean() > 0.9


@built
def test_snapshot_sides_and_markets_are_clean():
    s = pd.read_csv(HERE / "snapshots.csv.gz")
    assert set(s.market) <= {"spread", "total", "moneyline"}
    assert set(s.side) <= {"home", "away", "over", "under"}
    assert s.loc[s.market == "moneyline", "line"].isna().all()
    assert not s.duplicated(b.COLS).any()
