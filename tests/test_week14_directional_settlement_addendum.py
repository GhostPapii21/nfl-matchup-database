import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "research/week14_directional_settlement_20261216"
spec = importlib.util.spec_from_file_location("week14_settle", ROOT / "reproduce.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

def test_direction_and_threshold_are_required():
    assert mod.settle(None, 38.5, "Over") is None
    assert mod.settle(45, 38.5, "unknown") is None
    assert mod.settle("NaN", 38.5, "Over") is None
    assert mod.settle(6, 6, "Over") == "push"
    assert mod.settle(45, 38.5, "Over") == "win"
    assert mod.settle(45, 38.5, "Under") == "loss"

def test_addendum_preserves_explicit_unknowns_and_research_boundary():
    data = json.loads((ROOT / "week14-directional-settlement-addendum.v1.json").read_text())
    confirmed, unknown = data["settled"], data["unresolved"]
    assert not (confirmed.keys() & unknown.keys())
    assert len(confirmed) == 51 and len(unknown) == 27
    assert data["settlement_totals"] == {"win":40,"loss":11}
    assert data["projection_ready"] is False and data["production_weight"] == 0.0
    assert all("actual" not in r and "result" not in r and r["reason"] for r in unknown.values())
    assert all(r["nflverse_player_id"] and r["espn_player_id"] and r["official_gamebook_blob"] for r in confirmed.values())
    assert all(r["result"] == mod.settle(r["actual"], r["line"], r["side"]) for r in confirmed.values())
