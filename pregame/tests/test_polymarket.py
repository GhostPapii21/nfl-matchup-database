from datetime import datetime, timezone

from pregame import polymarket as PM


def market(kind, title, desc, yes, no, price="0.4", team="Houston Texans", **k):
    q = lambda v: None if v is None else {"value": str(v)}
    return {"sportsMarketType": kind, "title": title, "slug": "s", "feeCoefficient": 0.11,
            "marketSides": [{"long": True, "description": desc, "price": price, "quote": q(yes), "team": {"name": team}}, {"long": False, "description": "x", "quote": q(no)}]} | k


def test_spread_is_named_for_the_team_the_yes_ticket_is_on():
    m = market("football_team_full_game_spread", "Philadelphia Eagles wins by over 3.5 points", "+3.50", 0.83, 0.175, line=3.5)
    r = PM.rows_of("g", {"markets": [m]}, "t")[0]
    assert r["title"] == "Houston Texans +3.50" and r["line"] == 3.5 and r["yes"] == 0.83


def test_thirty_or_more_is_an_over_of_29_and_a_half():
    r = PM.rows_of("g", {"markets": [market("football_player_receiving_yards", "Amon-Ra St. Brown 30+ receiving yards", "Yes", 0.71, 0.3, line=30)]}, "t")[0]
    assert (r["player"], r["market"], r["line"]) == ("Amon-Ra St. Brown", "receiving_yards", 29.5)


def test_live_price_is_the_ask_not_the_bid_and_a_result_needs_a_finished_market():
    r = PM.rows_of("g", {"markets": [market("football_player_touchdowns", "A B 1+ touchdowns", "Yes", 0.53, 0.84, price="0.16", line=1)]}, "t")[0]
    assert r["yes"] == 0.53 and r["no"] == 0.84 and r["result"] is None
    d = PM.rows_of("g", {"markets": [market("football_player_touchdowns", "A B 1+ touchdowns", "Yes", None, None, price="0", line=1, status="MARKET_STATUS_RESOLVED")]}, "t")[0]
    assert d["result"] == "no"


def test_closing_price_never_comes_from_kickoff_or_later(monkeypatch):
    k = datetime(2026, 12, 25, 1, 15, tzinfo=timezone.utc)
    t = int(k.timestamp())
    monkeypatch.setattr(PM, "get", lambda p: {"history": [{"timestamp": t - 60, "longPrice": .4, "shortPrice": .61}, {"timestamp": t, "longPrice": .9, "shortPrice": .1}]})
    assert PM.last_before("s", k)[0] == .4


def test_slug_uses_the_rams_other_name():
    assert PM.slug({"away_team": "LA", "home_team": "SEA", "gameday": "2026-12-25"}) == "nfl-lar-sea-2026-12-25"
