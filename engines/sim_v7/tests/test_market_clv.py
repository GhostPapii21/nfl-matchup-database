"""CLV needs true pre-kickoff same-book closing quotes; trends avoid lookahead."""
from datetime import datetime,timedelta,timezone
import pandas as pd
import pytest
from engines.sim_v7 import market_clv as C
from engines.sim_v7 import historical_market_priors as H


K="2026-11-29T18:00:00Z"
def row(side,price,time,market="moneyline",line=None,book="draftkings"):
    return dict(side=side,book=book,market=market,price_american=price,
                line=line,captured_utc=time)


def test_moneyline_clv_uses_closing_novig_and_entry_payout():
    q=[row("CIN",-150,"2026-11-28T12:00:00Z"),
       row("NO",+130,"2026-11-28T12:00:00Z"),
       row("CIN",-200,"2026-11-29T17:45:00Z"),
       row("NO",+175,"2026-11-29T17:45:00Z")]
    r=C.evaluate(q,K,"draftkings","moneyline","CIN")
    assert r["status"]=="CLOSE_OBSERVED"
    assert r["beats_close"] and r["moneyline_clv_ev"]>0
    assert r["closing_fair_probability"]>C.implied_prob(-150)
    assert C.evaluate(q,K,"draftkings","moneyline","NO")["beats_close"] is False


def test_spread_and_total_clv_polarity_and_push_line():
    q=[row("CIN",-110,"2026-11-28T12:00:00Z","spread",-6.5),
       row("CIN",-110,"2026-11-29T17:50:00Z","spread",-7.5)]
    assert C.evaluate(q,K,"draftkings","spread","CIN")["clv_points"]==1
    t=[row("Over",-110,"2026-11-28T12:00:00Z","total",46.5),
       row("Over",-110,"2026-11-29T17:50:00Z","total",49.5)]
    assert C.evaluate(t,K,"draftkings","total","Over")["clv_points"]==3
    u=[row("Under",-110,"2026-11-28T12:00:00Z","total",49.5),
       row("Under",-110,"2026-11-29T17:50:00Z","total",46.5)]
    assert C.evaluate(u,K,"draftkings","total","Under")["clv_points"]==3


def test_stale_closing_quote_cannot_certify_clv():
    q=[row("CIN",-110,"2026-11-28T12:00:00Z")]
    assert C.evaluate(q,K,"draftkings","moneyline","CIN")["status"]=="MISSING_VALID_ENTRY_OR_CLOSE"
    assert C.evaluate(q+[row("CIN",-500,"2026-11-29T18:03:00Z")],
                      K,"draftkings","moneyline","CIN")["status"]=="MISSING_VALID_ENTRY_OR_CLOSE"


def test_mixed_books_or_missing_other_side_cannot_claim_fair_probability():
    q=[row("CIN",-110,"2026-11-28T12:00:00Z"),
       row("CIN",-150,"2026-11-29T17:50:00Z"),
       row("NO",+120,"2026-11-29T17:50:00Z",book="fanduel")]
    assert C.evaluate(q,K,"draftkings","moneyline","CIN")["status"]=="CLOSE_WITHOUT_MATCHED_TWO_WAY_PRICE"


def test_handle_source_missing_must_not_be_imputed():
    assert C.tickets_handle()["status"]=="MISSING_VERIFIED_PUBLIC_SPLITS"
    assert C.tickets_handle(70,85,source="book export",asof_utc="2026-11-29T16:00:00Z",book="draftkings")["large_bet_divergence"]==.15


def test_historical_spread_semantics_and_prior_season_leakage():
    rows=[]
    for season,hm,spread in [(2024,14,10.5),(2024,3,3),(2025,3,10.5),(2025,-7,-3),
                             (2026,100,10.5)]:
        rows.append({"season":season,"game_type":"REG","home_score":20+hm,
                     "away_score":20,"spread_line":spread,
                     "home_team":"CIN","away_team":"NO"})
    r=H.evaluate(pd.DataFrame(rows),2026,lookback_seasons=10)
    assert r["completed_regular_games"]==4
    assert 2026 not in r["seasons_used"]
    assert r["favorite_spread_bands"]["very_large_10_5_plus"]["favorite_ats"]["wins"]==1
    assert r["favorite_spread_bands"]["very_large_10_5_plus"]["favorite_ats"]["losses"]==1
    assert r["not_a_script_signal"] is True
