import pandas as pd
import pytest

from betmath import devig, ev_with_push
from market_scanner import clv_tracker as ct
from market_scanner import scan

A = pytest.approx
KO = "2026-11-15T18:00:00Z"


def q(book, market, sel, line, price, ts, player=None):
    return {"game_id": "2026_10_BUF_NYJ", "season": 2026, "week": 10, "kickoff_utc": KO, "book": book, "market": market,
            "player": player, "selection": sel, "line": line, "american": price, "alt": False, "snapshot_utc": ts,
            "ts_kind": "capture", "source": "t", "source_ref": "t", "pregame": ts < KO}


def frame(rows):
    return pd.DataFrame(rows)


def test_norm_player():
    assert scan.norm_player("Marvin Harrison Jr.") == "marvin harrison"
    assert scan.norm_player("D'Andre Swift") == "dandre swift"
    assert scan.norm_player(None) is None


def test_fair_probs_moneyline_and_props():
    sh = {"line_a": None, "novig_a": 0.6}
    assert scan.fair_probs("moneyline", "away", None, sh)["win"] == A(0.4)
    sp = {"line_a": 55.5, "novig_a": 0.52}
    assert scan.fair_probs("player_receiving_yards", "under", 55.5, sp)["win"] == A(0.48)
    assert scan.fair_probs("player_receiving_yards", "under", 54.5, sp) is None  # props: same line only


def test_fair_probs_spread_reprice_and_gap_limit():
    sh = {"line_a": -3.0, "novig_a": 0.5}
    same = scan.fair_probs("spread", "home", -3.0, sh)
    better = scan.fair_probs("spread", "home", -2.5, sh)
    assert better["push"] == 0 and better["win"] > same["win"]
    assert same["push"] > 0.05  # landing on 3
    assert scan.fair_probs("spread", "home", -7.0, sh) is None  # beyond MAX_LINE_GAP
    away = scan.fair_probs("spread", "away", 3.0, sh)
    assert away["win"] == A(same["lose"], abs=1e-6)


def test_price_quotes_uses_only_earlier_sharp_and_flags():
    rows = [q("pinnacle", "moneyline", "home", None, -150, "2026-11-14T12:00:00Z"),
            q("pinnacle", "moneyline", "away", None, 135, "2026-11-14T12:00:00Z"),
            q("fanduel", "moneyline", "away", None, 160, "2026-11-14T12:01:00Z"),
            # a later sharp move must not be visible to an earlier soft quote
            q("pinnacle", "moneyline", "home", None, -250, "2026-11-14T15:00:00Z"),
            q("pinnacle", "moneyline", "away", None, 210, "2026-11-14T15:00:00Z")]
    df = frame(rows)
    sharp = scan.sharp_pairs(df)
    priced = scan.price_quotes(scan.soft_quotes(df), sharp)
    assert len(priced) == 1
    r = priced.iloc[0]
    assert r.sharp_snapshot_utc == "2026-11-14T12:00:00Z"
    p_away = min(1 - devig([-150, 135], m)[0] for m in ("multiplicative", "power", "shin"))
    assert r.ev == A(ev_with_push(p_away, 0, 160), abs=1e-5)
    assert bool(r.flag)


def test_stale_sharp_not_used():
    rows = [q("pinnacle", "moneyline", "home", None, -150, "2026-11-14T08:00:00Z"),
            q("pinnacle", "moneyline", "away", None, 135, "2026-11-14T08:00:00Z"),
            q("fanduel", "moneyline", "away", None, 160, "2026-11-14T12:00:00Z")]
    df = frame(rows)
    assert scan.price_quotes(scan.soft_quotes(df), scan.sharp_pairs(df)).empty


def test_clv_against_close_and_results():
    rows = [q("pinnacle", "total", "over", 44.5, -110, "2026-11-14T12:00:00Z"),
            q("pinnacle", "total", "under", 44.5, -110, "2026-11-14T12:00:00Z"),
            q("pinnacle", "total", "over", 44.5, -130, "2026-11-15T17:50:00Z"),
            q("pinnacle", "total", "under", 44.5, 110, "2026-11-15T17:50:00Z"),
            q("fanduel", "total", "over", 44.5, 105, "2026-11-14T12:00:00Z")]
    df = frame(rows)
    sharp = scan.sharp_pairs(df)
    priced = scan.price_quotes(scan.soft_quotes(df), sharp)
    close = ct.closes(sharp, now="2026-12-01T00:00:00Z")
    g = ct.grade_clv(priced, close)
    r = g.iloc[0]
    assert r.clv_status == "ok" and r.close_lag_min == A(10.0) and bool(r.beat_close)
    assert r.p_close_win == A(devig([-130, 110])[0], abs=1e-5)
    res = pd.DataFrame([{"game_id": "2026_10_BUF_NYJ", "home_score": 24, "away_score": 21}])
    out = ct.grade_results(g, res)
    assert out.result.iloc[0] == "win" and out.profit.iloc[0] == A(1.05)


def test_grade_results_spread_signs():
    bets = pd.DataFrame([{"game_id": "g", "market": "spread", "selection": "home", "line": -3.0, "american": -110, "pkey": None},
                         {"game_id": "g", "market": "spread", "selection": "away", "line": 3.0, "american": -110, "pkey": None},
                         {"game_id": "g", "market": "spread", "selection": "away", "line": 3.5, "american": -110, "pkey": None}])
    res = pd.DataFrame([{"game_id": "g", "home_score": 20, "away_score": 17}])
    assert ct.grade_results(bets, res).result.tolist() == ["push", "push", "win"]


def test_summarize_reports_sample_sizes():
    g = pd.DataFrame([{"clv_status": "ok", "clv_prob_points": 0.02, "clv_pct": 0.04, "beat_close": True, "profit": 1.0,
                       "result": "win", "ev": 0.03},
                      {"clv_status": "ok", "clv_prob_points": -0.01, "clv_pct": -0.02, "beat_close": False, "profit": -1.0,
                       "result": "lose", "ev": 0.03}])
    s = ct.summarize(g).iloc[0]
    assert s.bets == 2 and s.n_clv == 2 and s.clv_pts == A(0.5) and s.beat_close == A(50) and s.roi == A(0)
