"""Slip generator tests (refs NFL-106). Fixtures are EXAMPLE DATA (see fixtures_example.py)."""
import json
from pathlib import Path

import pytest

from research.slip_generator import board, clv, odds, rules
from research.slip_generator.correlation import joint
from research.slip_generator.generator import LEG_COUNTS, build_legs, generate, guard
from research.slip_generator.tests.fixtures_example import example_board, example_slate

ROOT = Path(__file__).resolve().parents[3]
REPO_STORE = ROOT / "learning" / "lessons_store" / "lessons_shadow.json"


def _quotes():
    b, _ = example_board()
    q = []
    for g in b:
        q += board.load_rows(g["rows"], g["game_id"], g["retrieved_utc"], g["source"])
    return q


# ---- no-vig math
def test_no_vig_multiplicative_and_power():
    r = odds.no_vig([-110, -110])
    assert r["fair_p"] == [0.5, 0.5] and [abs(x) for x in r["fair_american"]] == [100, 100] and abs(r["overround"] - 0.04762) < 1e-4
    r = odds.no_vig([-200, 160], "multiplicative")
    assert abs(sum(r["fair_p"]) - 1) < 1e-4
    p = odds.no_vig([-200, 160], "power")
    assert abs(sum(p["fair_p"]) - 1) < 1e-4 and p["fair_p"][0] > r["fair_p"][0]  # power shades the longshot more


def test_no_vig_on_every_two_way_market_both_sides():
    pairs = board.pair_markets(_quotes())
    two = [m for m in pairs if m["two_way"]]
    assert {m["market"] for m in two} >= {"spread", "total", "receiving_yards"}
    for m in two:
        assert len(m["sides"]) == 2
        assert abs(sum(s["fair_p"] for s in m["sides"]) - 1) < 1e-3
        assert all(s["fair_american"] is not None and s["fair_american_power"] is not None for s in m["sides"])
    one = [m for m in pairs if not m["two_way"]]
    assert one and all(s["fair_p"] == "unknown" for m in one for s in m["sides"])  # alt ladder: one-sided -> unknown


# ---- shopping / mismatch / arbs
def test_best_price_selection():
    best = [s for s in board.shop(_quotes()) if s["market"] == "receiving_yards" and s["side"] == "over" and s["line"] == 50.5]
    assert best and all(s["best_book"] == "draftkings" and s["best_american"] == 100 and s["n_books"] == 3 for s in best)


def test_mismatch_flag_line_and_novig():
    q = board.load_rows([
        {"book": "fanduel", "market": "receiving_yards", "player": "X", "side": "Over", "line": 50.5, "american": -110},
        {"book": "draftkings", "market": "receiving_yards", "player": "X", "side": "Over", "line": 57.5, "american": -110},
        {"book": "betmgm", "market": "receiving_yards", "player": "X", "side": "Over", "line": 51.5, "american": -110}], "G")
    mm = board.mismatches(q)
    assert any(m["type"] == "line" and m["gap"] == 7.0 for m in mm)
    assert not board.mismatches(q, line_gap=10.0)
    rows = []
    for b, o, u in (("fanduel", -110, -110), ("draftkings", -112, -108), ("betmgm", -160, 130)):
        rows += [{"book": b, "market": "total", "side": "Over", "line": 44.5, "american": o},
                 {"book": b, "market": "total", "side": "Under", "line": 44.5, "american": u}]
    mm = board.mismatches(board.load_rows(rows, "G"))
    assert any(m["type"] == "novig" and m["book"] == "betmgm" for m in mm)


def test_arbitrage_detection_and_stake_split():
    q = board.load_rows([
        {"book": "fanduel", "market": "total", "side": "Over", "line": 44.5, "american": 110},
        {"book": "fanduel", "market": "total", "side": "Under", "line": 44.5, "american": -130},
        {"book": "draftkings", "market": "total", "side": "Over", "line": 44.5, "american": -125},
        {"book": "draftkings", "market": "total", "side": "Under", "line": 44.5, "american": 105},
        {"book": "consensus", "market": "total", "side": "Over", "line": 44.5, "american": 300, "reference_only": True}], "G")
    arbs = board.arbitrage(q)
    assert len(arbs) == 1
    a = arbs[0]
    assert {l["book"] for l in a["legs"]} == {"fanduel", "draftkings"}  # reference book never used
    assert a["implied_sum"] < 1 and abs(sum(l["stake_per_100"] for l in a["legs"]) - 100) < 0.02
    assert a["profit_per_100"] > 0 and "detection only" in a["warning"]
    assert not board.arbitrage(_quotes())


# ---- exclusions / gates / weather
def test_exclusion_rules():
    g = {"three_of_four": True, "current_qb": True}
    assert any("passing yards" in r for r in rules.exclusion_reasons({"market": "passing_yards", "gates": g, "p_hit": .7}))
    assert any("< 50%" in r for r in rules.exclusion_reasons({"market": "rushing_yards", "position": "RB", "carry_share": .45, "gates": g, "p_hit": .7}))
    assert any("unknown" in r for r in rules.exclusion_reasons({"market": "rushing_yards", "position": "RB", "gates": g, "p_hit": .7}))
    assert any("MODEL-SUSPECT" in r for r in rules.exclusion_reasons({"market": "receiving_yards", "median": 70, "line": 55.5, "gates": g, "p_hit": .7}))
    assert any("3-of-4" in r for r in rules.exclusion_reasons({"market": "receptions", "gates": {"current_qb": True}, "p_hit": .7}))
    assert any("current-QB" in r for r in rules.exclusion_reasons({"market": "receptions", "gates": {"three_of_four": True, "current_qb": False}, "p_hit": .7}))
    assert not rules.exclusion_reasons({"market": "receptions", "gates": g, "p_hit": .7})


def test_weather_is_flag_only():
    s = example_slate()
    s2 = json.loads(json.dumps(s))
    for c in s2["candidates"]:
        c["weather"] = "wind 25 mph"
    q = _quotes()
    a, ea, _, _ = build_legs(s, q)
    b, eb, _, _ = build_legs(s2, q)
    assert [(l["label"], l["p"], l["line"], l["edge"]) for l in a] == [(l["label"], l["p"], l["line"], l["edge"]) for l in b]
    assert len(ea) == len(eb) and all(any("weather flag only" in f for f in l["flags"]) for l in b)


def test_script_alignment_conflicts():
    legs = [{"game_id": "G", "kind": "total", "side": "under"},
            {"game_id": "G", "kind": "prop", "side": "over", "market": "receiving_yards", "team": "A"}]
    assert rules.script_conflicts(legs)
    assert rules.script_conflicts([{"game_id": "G", "kind": "spread", "side": "A"}, {"game_id": "G", "kind": "spread", "side": "B"}])
    assert not rules.script_conflicts([{"game_id": "G", "kind": "total", "side": "over"},
                                       {"game_id": "G", "kind": "prop", "side": "over", "market": "receiving_yards"}])


def test_safe_alt_only_on_strong_read():
    c = {"kind": "prop", "side": "over", "median": 70, "line": 55.5}
    rungs = [{"kind": "main", "line": 55.5, "p": .66, "fair_p": .5}, {"kind": "alt", "line": 44.5, "p": .82, "fair_p": .75}]
    r, why = rules.select_rung(c, rungs)
    assert r["line"] == 44.5 and "SAFE ALT" in why
    weak = [{"kind": "main", "line": 55.5, "p": .53, "fair_p": .5}, rungs[1]]
    r, why = rules.select_rung(c, weak)
    assert r["kind"] == "main" and "not strong" in why


# ---- leg-count selection
@pytest.mark.parametrize("n", LEG_COUNTS)
def test_leg_count_selection(n):
    o = generate(example_slate(), _quotes(), n, sims=20_000, store_path=REPO_STORE)
    assert o["slips"] and all(s["legs_n"] == n == len(s["legs"]) for s in o["slips"])
    assert o["projection_ready"] is False and o["generator_rules_adopted"] is False and o["nfl_cash"] is False
    assert o["example_data"] is True
    for s in o["slips"]:
        assert not any(l["market"] == "passing_yards" for l in s["legs"])
        assert len({l["player"] for l in s["legs"]}) == n


def test_invalid_leg_count():
    with pytest.raises(ValueError):
        generate(example_slate(), _quotes(), 7)


# ---- correlation direction (quarantined SGP lessons, walk-forward)
def test_correlation_adjustment_direction():
    over = [{"label": "wr", "game_id": "G", "kind": "prop", "player": "W", "team": "A", "role": "R1", "market": "receiving_yards", "side": "over", "p": .6},
            {"label": "tot", "game_id": "G", "kind": "total", "side": "over", "p": .55}]
    j = joint(over, "2026-12-20", n=100_000, store_path=REPO_STORE)
    assert j["p_correlated"] > j["p_independent"] + 0.01
    under = [dict(over[0], side="under"), over[1]]
    j2 = joint(under, "2026-12-20", n=100_000, store_path=REPO_STORE)
    assert j2["p_correlated"] < j2["p_independent"] - 0.01
    j0 = joint(over, "2026-12-01", n=100_000, store_path=REPO_STORE)  # before the SGP evidence date: nothing usable
    assert j0["p_correlated"] == j0["p_independent"] and j0["unknown_pairs"] == 1


def test_negative_pair_excluded_and_same_player_never_stacked():
    legs = [{"label": "rb", "game_id": "G", "kind": "prop", "player": "R", "team": "A", "role": "RB1", "market": "rushing_yards", "side": "over", "p": .6},
            {"label": "rb2", "game_id": "G", "kind": "prop", "player": "S", "team": "B", "role": "RB1", "market": "rushing_yards", "side": "over", "p": .6}]
    assert joint(legs, "2026-12-20", n=10_000, store_path=REPO_STORE)["excluded_pairs"]
    same = [legs[0], dict(legs[0], label="rb td", market="anytime_td")]
    assert joint(same, "2026-12-20", n=10_000, store_path=REPO_STORE)["excluded_pairs"]


# ---- Kelly
def test_kelly_full_vs_fractional_and_cap():
    full = rules.kelly(0.6, 100, 1000, "full", cap_pct=1.0)
    q = rules.kelly(0.6, 100, 1000, "quarter", cap_pct=1.0)
    assert abs(full["kelly_full_fraction"] - 0.2) < 1e-9 and full["stake"] == 200.0 and q["stake"] == 50.0
    capped = rules.kelly(0.6, 100, 1000, "full", cap_pct=0.01)
    assert capped["stake"] == 10.0 and capped["capped"] is True
    assert rules.kelly(0.6, 100, 1000, "full", cap_pct=1.0, cap_abs=25)["stake"] == 25.0
    assert rules.kelly(0.4, 100, 1000, "full")["stake"] == 0.0
    assert rules.kelly(0.6, 100, 1000, fraction=0.1, cap_pct=1.0)["stake"] == 20.0
    assert any("NFL-49" in w for w in rules.RISK_WARNINGS) and any("Full Kelly" in w for w in rules.RISK_WARNINGS)


# ---- CLV
def test_clv_with_and_without_closing():
    r = clv.leg_clv(100, -110, 0.52)
    assert abs(r["price_clv"] - (2.0 / (1 + 100 / 110) - 1)) < 1e-4 and abs(r["novig_clv_pp"] - 0.02) < 1e-9
    assert abs(r["ev_at_close"] - 0.04) < 1e-9
    n = clv.leg_clv(100)
    assert n == {"price_clv": "unknown", "novig_clv_pp": "unknown", "ev_at_close": "unknown"}
    assert clv.slip_clv([r, n])["price_clv"] == "unknown"
    assert clv.slip_clv([r, r])["price_clv"] > 0


def test_clv_log_and_grade(tmp_path):
    o = generate(example_slate(), _quotes(), 4, sims=10_000, store_path=REPO_STORE, top=1)
    log = tmp_path / "bets.jsonl"
    clv.log_slip(o["slips"][0], log, o["generated_et"])
    g = clv.grade(log, _quotes())
    assert g[0]["price_clv"] == 0.0  # closing == bet board in this example
    g2 = clv.grade(log, [])
    assert g2[0]["price_clv"] == "unknown" and all(l["novig_clv_pp"] == "unknown" for l in g2[0]["legs"])


# ---- shadow guard + no projection-weight contamination
def test_output_guard():
    with pytest.raises(RuntimeError):
        guard(ROOT / "pregame" / "x")
    with pytest.raises(RuntimeError):
        guard(ROOT / "engines" / "x")


def test_generator_never_touches_projection_files():
    from slip_construction.lessons import protected_hashes
    before = protected_hashes(ROOT)
    store_before = REPO_STORE.read_bytes()
    generate(example_slate(), _quotes(), 5, sims=10_000, store_path=REPO_STORE)
    assert protected_hashes(ROOT) == before and REPO_STORE.read_bytes() == store_before
