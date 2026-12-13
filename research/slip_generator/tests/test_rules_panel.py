"""Correlated Leg Rules panel tests (refs NFL-106). EXAMPLE DATA fixtures."""
import json
import subprocess
import sys
from pathlib import Path

from research.slip_generator import mirror, rules_panel
from research.slip_generator.generator import generate, market_md, market_report, slips_md
from research.slip_generator.tests.fixtures_example import example_slate
from research.slip_generator.tests.test_slip_generator import REPO_STORE, _quotes
from research.slip_generator.tests.test_mirror import _slip

ROOT = Path(__file__).resolve().parents[3]
EXACT = [
    "Build around one game script — not a list of players you like.",
    "Stay at 2–3 legs for SGPs. Beyond 3 the margin compounds faster than any correlation benefit.",
    "Price every leg straight first. If you wouldn’t bet the leg alone, don’t add it.",
    "Check the correlation tax. Multiply the straight prices and compare to the SGP price. If the SGP pays less than ~70% of the independent price, the correlation discount is steep.",
    "Avoid negative pairs unless you have a specific reason the book is wrong about the script.",
]


def test_rules_text_matches_exactly():
    assert rules_panel.rules() == EXACT
    md = rules_panel.rules_markdown()
    for s in ["QB + WR1", "QB TDs + WR1 TD", "favorite + RB1 rushing", "high total + QB pass yards",
              "Reference only — passing-yards legs stay off NFL slips (standing rule); the generator excludes them.",
              "team Under + star Over", "opposing RBs both Over", "empirical_pairs.json"]:
        assert s in md


def test_panel_at_top_of_markdown_reports():
    o = generate(example_slate(), _quotes(), 4, sims=10_000, store_path=REPO_STORE)
    md = slips_md(o)
    assert md.startswith("<details open>\n<summary><b>Correlated Leg Rules</b></summary>") and "</details>" in md
    assert all(r in md for r in EXACT)
    mr = market_md(market_report(_quotes(), []))
    assert mr.startswith("<details open>")
    mm = mirror.to_md(mirror.build(_slip(), _quotes(), n=10_000, store_path=REPO_STORE))
    assert mm.startswith("<details open>") and EXACT[3] in mm
    assert "Correlated Leg Rules check" in md and "Correlated Leg Rules check, slip A" in mm


def test_terminal_box_and_rules_flag():
    box = rules_panel.terminal_box()
    assert box.startswith("┌") and "CORRELATED LEG RULES" in box and EXACT[0] in box
    for mod in ("research.slip_generator", "research.slip_generator.mirror"):
        r = subprocess.run([sys.executable, "-m", mod, "--rules"], cwd=ROOT, capture_output=True, text=True)
        flat = " ".join(ln.strip("│ ").strip() for ln in r.stdout.splitlines())
        assert r.returncode == 0 and r.stdout.startswith("┌") and all(x in flat or " ".join(x.split()) in " ".join(flat.split()) for x in EXACT), mod
    r = subprocess.run([sys.executable, "-m", "research.slip_generator", "--slate", "research/slip_generator/examples/example_slate.json",
                        "--board", *sorted(str(p) for p in (ROOT / "research/slip_generator/examples").glob("example_board_*.json")),
                        "--legs", "4", "--out", "/workspace/tmp/slipgen_panel_cli"], cwd=ROOT, capture_output=True, text=True)
    assert r.returncode == 0 and r.stdout.startswith("┌")


def test_annotations_do_not_alter_numbers():
    o = generate(example_slate(), _quotes(), 5, sims=10_000, store_path=REPO_STORE, bankroll=1000)
    for s in o["slips"]:
        assert s["hit_rate_independent"] == round(__import__("math").prod(l["p"] for l in s["legs"]), 5)
        ra = s["rules_annotations"]
        assert ra["correlation_tax_ratio"].startswith("unknown") and "reference only" in ra["note"]
    m = mirror.build(_slip(), _quotes(), stake_a=10, stake_b=5, n=20_000, store_path=REPO_STORE)
    p = m["probabilities"]
    legs = [dict(l) for l in _slip()["legs"]]
    before = json.dumps(legs, sort_keys=True)
    rules_panel.annotate(legs)
    assert json.dumps(legs, sort_keys=True) == before
    assert abs(p["p_A"] + p["p_B"] - p["p_shared_all_hit"]) < 1e-9 and m["worst_case"] == -15.0


def test_annotation_flags():
    legs = [{"game_id": "G", "kind": "prop", "player": f"W{i}", "position": "WR", "market": "receiving_yards", "side": "over",
             "team": "A", "label": f"W{i}"} for i in range(4)]
    a = rules_panel.annotate(legs)
    assert any("Rule 2" in f for f in a["flags"])
    trap = [{"game_id": "G", "kind": "total", "side": "under", "label": "under"},
            {"game_id": "G", "kind": "prop", "player": "W", "position": "WR", "market": "receiving_yards", "side": "over", "label": "W"},
            {"game_id": "G", "kind": "prop", "player": "R1", "position": "RB", "team": "A", "market": "rushing_yards", "side": "over", "label": "R1"},
            {"game_id": "G", "kind": "prop", "player": "R2", "position": "RB", "team": "B", "market": "rushing_yards", "side": "over", "label": "R2"}]
    f = " | ".join(rules_panel.annotate(trap)["flags"])
    assert "game under" in f and "opposing RBs both over" in f and f.count("opposing RBs") == 1
    assert rules_panel.tax_ratio(3.0, [2.0, 2.0]) == 0.75 and rules_panel.tax_ratio(None, [2.0]) is None
    steep = rules_panel.annotate(legs[:2], sgp_price=2.5, straight_prices=[2.0, 2.0])
    assert steep["correlation_tax_ratio"].startswith("0.625") and "steep" in steep["correlation_tax_ratio"]
