import pytest

from rico_slips import boost as B


def test_a_boost_raises_the_winnings_not_the_stake():
    assert B.boosted(13.5, .5) == 1 + 12.5 * 1.5 and B.boosted(2.0, 0) == 2.0
    v = B.value(.0625, 13.5, .5)
    assert v["needs"] == pytest.approx(1 / 19.75) and v["ret"] == pytest.approx(.0625 * 19.75 - 1)


def test_the_floor_is_the_boost_that_breaks_even():
    v = B.value(.0625, 13.5)
    assert v["ret"] < 0 and B.value(.0625, 13.5, v["floor"])["ret"] == pytest.approx(0)
    assert B.value(.5, 2.5)["floor"] == 0


@pytest.mark.parametrize("d,b", [(1.0, .3), (2.0, -.1), (2.0, 30)])
def test_bad_input_is_refused(d, b):
    with pytest.raises(ValueError):
        B.boosted(d, b)


def test_command_line(capsys):
    B.main(["--price", "1250", "--boost", "50", "--chance", "7"])
    assert "18.75 to 1" in capsys.readouterr().out


def test_cheap_legs_compares_the_same_number_and_the_right_side():
    r = lambda b, m, s, l, a: dict(book=b, market=m, side=s, line=l, american=a)
    ko = "2026-12-25T01:15:00Z"
    doc = {"game_id": "2026_16_HOU_PHI", "retrieved_utc": "2026-12-24T14:00:00+00:00", "rows": [
        r("fanduel", "h1_spread", "Philadelphia Eagles", 1.5, 144), r("fanduel", "h1_spread", "Houston Texans", -1.5, -180), r("fanduel", "q1_total", "Over", 6.5, -110),
        r("pinnacle", "h1_spread", "PHI", 1.5, 130), r("pinnacle", "h1_spread", "HOU", -1.5, -150), r("pinnacle", "q1_total", "Over", 7.5, 100), r("pinnacle", "q1_total", "Under", 7.5, -120)]}
    legs = B.cheap_legs(doc, ko)
    with pytest.raises(ValueError):
        B.cheap_legs(doc | {"retrieved_utc": "2026-12-25T02:00:00Z"}, ko)
    assert [(x["market"], x["side"]) for x in legs] == [("h1_spread", "PHI"), ("h1_spread", "HOU")]          # no sharp price on 6.5, so that total is left out
    fair = (1 / 2.3) / (1 / 2.3 + 1 / (1 + 100 / 150))
    assert legs[0]["fair"] == pytest.approx(fair, abs=1e-4) and legs[0]["ret"] == pytest.approx(fair * 2.44 - 1, abs=1e-3)
