import pytest

from pregame import line_shop as LS


def lock(**k):
    return dict(made_at="2026-01-01T00:00:00+00:00", game="2026_01_AAA_BBB", score=dict(AAA=24, BBB=17, margin_sd=13, total_sd=13), rain={"receptions": .9},
                players=[dict(team="AAA", player="Al Bo Jr.", market="rec_yds", projection=50, quantiles=list(range(1, 100)))]) | k


def row(book, market, side, line, price, player=None):
    return dict(book=book, market=market, side=side, line=line, american=price, player=player)


ROWS = [row("fanduel", "receiving_yards", "Over", 34.5, -113, "Al Bo Jr."), row("fanduel", "receiving_yards", "Under", 34.5, -113, "Al Bo Jr."),
        row("fanduel", "receiving_yards", "Over", 32.5, -113, "Al Bo"), row("fanduel", "receiving_yards", "Under", 32.5, -113, "Al Bo"),
        row("pinnacle", "spread", "BBB", 6.5, -107), row("pinnacle", "spread", "AAA", -6.5, -103), row("pinnacle", "total", "Over", 35.5, 100), row("pinnacle", "total", "Under", 35.5, -110)]


def test_prices_pulled_before_the_lock_are_refused():
    with pytest.raises(SystemExit):
        LS.shop(lock(), dict(retrieved_utc="2025-12-31T00:00:00+00:00", rows=ROWS))


def test_own_feed_wins_and_every_market_is_priced():
    r = {x["market"]: x for x in LS.shop(lock(), dict(retrieved_utc="2026-01-02T00:00:00+00:00", rows=ROWS))}
    assert r["rec_yds"]["quotes"]["fanduel"] == (34.5, -113, -113) and r["rec_yds"]["best"]["side"] == "Over"
    assert r["spread"]["best"]["side"] == "AAA -6.5" and r["total"]["best"]["side"] == "Over"
    assert r["rec_yds"]["quotes"]["betmgm"] is None


def test_rain_thins_whole_catches():
    p = dict(market="receptions", quantiles=[6 * .9] * 99)
    assert LS.chance_over(p, 5.5, {"receptions": .9}) == pytest.approx(.9 ** 6, abs=.01)
