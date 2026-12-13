"""Mirror-with-one-flip tests (refs NFL-106). EXAMPLE DATA fixtures."""
import json
from pathlib import Path

import pytest

from research.slip_generator import board, clv, mirror
from research.slip_generator.tests.fixtures_example import example_board

ROOT = Path(__file__).resolve().parents[3]
STORE = ROOT / "learning" / "lessons_store" / "lessons_shadow.json"
G = {"three_of_four": True, "current_qb": True}


def _quotes():
    b, _ = example_board()
    q = []
    for g in b:
        q += board.load_rows(g["rows"], g["game_id"])
    return q


def _slip(ps=(0.62, 0.64, 0.57)):
    legs = []
    for i, p in enumerate(ps, 1):
        legs.append({"game_id": f"EX_{i}_A{i}_B{i}", "kind": "prop", "player": f"Example WR A{i}", "team": f"A{i}",
                     "position": "WR", "role": "R1", "market": "receiving_yards", "side": "over", "line": 50.5, "p": p,
                     "p_hit": p, "median": 55.0, "gates": G})
    return {"as_of": "2026-12-20", "example_data": True, "legs": legs}


def test_auto_flip_is_lowest_p_and_manual_flip():
    o = mirror.build(_slip(), _quotes(), n=20_000, store_path=STORE)
    assert o["flip_index"] == 2 and o["label"] == mirror.LABEL and "NOT ARBITRAGE" in o["label"]
    m = mirror.build(_slip(), _quotes(), flip=0, n=20_000, store_path=STORE)
    assert m["flip_index"] == 0 and m["flip_rule"] == "manual"
    s = _slip(); s["legs"][1]["flip_candidate"] = True
    assert mirror.build(s, _quotes(), n=20_000, store_path=STORE)["flip_index"] == 1


def test_other_legs_unchanged_and_books_differ():
    o = mirror.build(_slip(), _quotes(), n=20_000, store_path=STORE)
    assert o["status"] == "OK" and o["book_A"] != o["book_B"]
    a, b = o["slip_A"]["legs"], o["slip_B"]["legs"]
    key = lambda l: (l["player"], l["market"], l["side"], l["line"])
    assert [key(l) for l in a[:2]] == [key(l) for l in b[:2]]
    assert a[2]["side"] == "over" and b[2]["side"] == "under" and b[2]["flipped"]


def test_settlement_logic():
    assert mirror.outcome(["hit", "miss"], "hit") == {"A": False, "B": False, "why": "a shared leg missed: both lose"}
    assert mirror.outcome(["hit", "miss"], "miss")["B"] is False
    r = mirror.outcome(["hit", "hit"], "hit"); assert r["A"] and not r["B"]
    r = mirror.outcome(["hit", "hit"], "miss"); assert r["B"] and not r["A"]


def test_probabilities_exactly_one_wins():
    o = mirror.build(_slip(), _quotes(), n=50_000, store_path=STORE)
    p = o["probabilities"]
    assert abs(p["p_A"] + p["p_B"] - p["p_shared_all_hit"]) < 1e-9
    assert abs(p["p_A"] + p["p_B"] + p["p_both_lose"] - 1) < 1e-9


def test_ev_best_worst_math():
    m = mirror.settle_money(10, 4.0, 5, 6.0)
    assert m == {"if_A_wins": 25.0, "if_B_wins": 15.0, "if_both_lose": -15.0}
    o = mirror.build(_slip(), _quotes(), stake_a=10, stake_b=5, n=50_000, store_path=STORE)
    p, mo = o["probabilities"], o["outcomes"]
    assert o["worst_case"] == -15.0 and o["best_case"] == max(mo["if_A_wins"], mo["if_B_wins"])
    ev = p["p_A"] * mo["if_A_wins"] + p["p_B"] * mo["if_B_wins"] + p["p_both_lose"] * mo["if_both_lose"]
    assert abs(o["expected_value"] - ev) < 1e-3


def test_kelly_cap_on_total_and_no_vig_every_leg():
    o = mirror.build(_slip(), _quotes(), bankroll=1000, kelly_mode="full", cap_pct=0.01, n=20_000, store_path=STORE)
    assert o["total_stake"] <= 10.0 + 1e-6
    assert len(o["no_vig_every_leg"]) == 4 and all(x["fair_p"] != "unknown" for x in o["no_vig_every_leg"])


def test_unavailable_when_flip_not_offered():
    q = [x for x in _quotes() if not (x["pkey"] == "example wr a3" and x["side"] == "under" and x["book"] != "fanduel")]
    q = [x for x in q if not (x["pkey"] == "example wr a3" and x["side"] == "over" and x["book"] != "fanduel")]
    o = mirror.build(_slip(), q, n=20_000, store_path=STORE)
    assert o["status"] == "UNAVAILABLE" and o["unavailable"]["slip_B"]


def test_exclusion_rules_apply():
    s = _slip(); s["legs"][0]["market"] = "passing_yards"
    o = mirror.build(s, _quotes(), n=20_000, store_path=STORE)
    assert o["status"] == "EXCLUDED" and "NOT ARBITRAGE" in o["label"]


def test_clv_logs_both_slips(tmp_path):
    o = mirror.build(_slip(), _quotes(), n=20_000, store_path=STORE)
    log = tmp_path / "m.jsonl"
    for k in ("slip_A", "slip_B"):
        clv.log_slip(o[k], log, "now")
    g = clv.grade(log, _quotes())
    assert len(g) == 2 and all(x["price_clv"] == 0.0 for x in g)
