"""R6: every implied total names its book, or says it is a fallback."""
import copy

import pytest

from engines import market_contract as MC

AS_OF = "2026-12-22T21:00:00+00:00"
KICK = "2026-12-27T18:00:00+00:00"


def quote(line, at="2026-12-22T20:06:12+00:00"):
    return {"line": line, "last_update": at, "source": "direct"}


def board(**books):
    """books: name -> (home spread, total)"""
    return {"game": {"home": "NO", "away": "ARI"},
            "market": {"home_spread": -6.0, "total": 44.0, "source": "nflverse schedule (consensus line)"},
            "books": {"markets": {"spread": {"sides": ["NO", "ARI"], "books": {b: quote(v[0]) for b, v in books.items()}},
                                  "total": {"sides": ["Over", "Under"], "books": {b: quote(v[1]) for b, v in books.items()}}}}}


def resolve(b, **kw):
    return MC.resolve(b, as_of=kw.pop("as_of", AS_OF), kickoff=KICK, **kw)


def test_pinnacle_is_used_and_labelled():
    m = resolve(board(pinnacle=(-6.5, 45.0), fanduel=(-7.0, 44.5)))
    assert (m["source_status"], m["book"], m["home_spread"], m["total"]) == ("APPROVED_BOOK", "pinnacle", -6.5, 45.0)
    assert m["last_update_utc"] == "2026-12-22T20:06:12+00:00" and m["quote_origin"] == "direct"
    assert m["implied"] == {"NO": 25.75, "ARI": 19.25}
    assert m["research_only"] is False


@pytest.mark.parametrize("name", ["fanduel", "draftkings", "betmgm"])
def test_missing_pinnacle_uses_the_next_approved_book_by_name(name):
    m = resolve(board(**{name: (-6.5, 45.0)}))
    assert m["source_status"] == "APPROVED_BOOK" and m["book"] == name


@pytest.mark.parametrize("name", ["bet365", "williamhill_us", "betrivers", "consensus", "open"])
def test_unapproved_source_is_never_used(name):
    m = resolve(board(**{name: (-1.0, 60.0)}))
    assert m["source_status"] == "SCHEDULE_CONSENSUS_FALLBACK"
    assert m["book"] is None and m["total"] == 44.0 and name in m["ignored_unapproved"]


def test_schedule_fallback_is_named_and_research_only():
    m = resolve(board())
    assert m["source_status"] == "SCHEDULE_CONSENSUS_FALLBACK"
    assert m["research_only"] is True and m["confidence"] == "DEGRADED"
    assert "schedule" in m["label"].lower()


def test_no_line_anywhere_is_missing_not_zero():
    b = board()
    b["market"] = {}
    m = resolve(b)
    assert m["source_status"] == "MISSING" and m["implied"] is None and m["research_only"] is True


def test_spread_and_total_never_mix_books():
    b = board(pinnacle=(-6.5, 45.0), fanduel=(-7.0, 44.5))
    del b["books"]["markets"]["total"]["books"]["pinnacle"]
    m = resolve(b)
    assert (m["book"], m["home_spread"], m["total"]) == ("fanduel", -7.0, 44.5)


def test_spread_sign_follows_the_listed_side():
    b = board(pinnacle=(6.5, 45.0))
    b["books"]["markets"]["spread"]["sides"] = ["ARI", "NO"]
    assert resolve(b)["home_spread"] == -6.5


@pytest.mark.parametrize("at,reason", [
    ("2026-12-22T22:00:00+00:00", "QUOTE_AFTER_AS_OF"), ("2026-12-22T20:06:12", "QUOTE_TIMESTAMP_INVALID"),
    (None, "QUOTE_TIMESTAMP_INVALID"),
])
def test_future_or_untimed_quote_is_rejected_with_a_reason(at, reason):
    b = board(pinnacle=(-6.5, 45.0))
    b["books"]["markets"]["spread"]["books"]["pinnacle"]["last_update"] = at
    m = resolve(b)
    assert m["source_status"] == "SCHEDULE_CONSENSUS_FALLBACK"
    assert {"book": "pinnacle", "reason": reason} in m["rejected"]


def test_quote_after_kickoff_is_rejected():
    b = board(pinnacle=(-6.5, 45.0))
    for k in ("spread", "total"):
        b["books"]["markets"][k]["books"]["pinnacle"]["last_update"] = "2026-12-27T18:05:00+00:00"
    m = resolve(b, as_of="2026-12-27T18:10:00+00:00")
    assert {"book": "pinnacle", "reason": "QUOTE_AFTER_KICKOFF"} in m["rejected"]


def test_old_quote_keeps_its_book_name_but_is_degraded():
    m = resolve(board(pinnacle=(-6.5, 45.0)), as_of="2026-12-25T21:00:00+00:00")
    assert m["source_status"] == "APPROVED_BOOK_STALE" and m["book"] == "pinnacle"
    assert m["research_only"] is True and m["quote_age_hours"] > 24


def test_fresh_second_book_beats_a_stale_first_one():
    b = board(pinnacle=(-6.5, 45.0), fanduel=(-7.0, 44.5))
    for k in ("spread", "total"):
        b["books"]["markets"][k]["books"]["fanduel"]["last_update"] = "2026-12-25T20:00:00+00:00"
    m = resolve(b, as_of="2026-12-25T21:00:00+00:00")
    assert (m["source_status"], m["book"]) == ("APPROVED_BOOK", "fanduel")


def test_dashboard_implied_points_use_the_same_contract():
    from dashboard.build import implied_points, market_input
    pk = copy.deepcopy(board(pinnacle=(-6.5, 45.0))) | {"generated_utc": AS_OF}
    assert implied_points(pk) == {"NO": 25.75, "ARI": 19.25}
    assert market_input(pk)["book"] == "pinnacle"
    pk["books"] = {}
    assert market_input(pk)["source_status"] == "SCHEDULE_CONSENSUS_FALLBACK"


def test_simulation_config_carries_the_market_label(historical_dashboard_board):
    from engines.input_manifest import WEEK12_REPLAY
    from engines.sim_v7 import cli
    b = historical_dashboard_board("2026_12_NO_CIN")
    cfg, _ = cli.game_config("2026_12_NO_CIN", as_of=b["board_built_utc"], replay=WEEK12_REPLAY)
    m = cfg["market_input"]
    assert m["source_status"] in MC.STATUSES and m["implied"] == cfg["implied"]
    assert m["book"] in (*MC.APPROVED_BOOKS, None)


def test_simulated_line_probabilities_only_list_approved_books():
    from engines.sim_v7 import cli
    b = board(pinnacle=(-6.5, 45.0), bet365=(-6.5, 44.5), consensus=(-6.0, 44.0))
    lines = cli.book_lines(b, {})
    assert {x["book"] for k in ("spread", "total") for x in lines[k]["lines"]} == {"pinnacle"}
