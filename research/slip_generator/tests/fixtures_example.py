"""EXAMPLE DATA ONLY (test fixtures). Not real players, prices or projections."""
from __future__ import annotations

EXAMPLE_NOTE = "EXAMPLE DATA - fixture for tests/demo only; not real players, prices or projections"


def _rows(g, a, b):
    rows = [
        {"book": "fanduel", "market": "spread", "player": None, "side": a, "line": -3.5, "american": -110},
        {"book": "fanduel", "market": "spread", "player": None, "side": b, "line": 3.5, "american": -110},
        {"book": "draftkings", "market": "spread", "player": None, "side": a, "line": -3.5, "american": -105},
        {"book": "draftkings", "market": "spread", "player": None, "side": b, "line": 3.5, "american": -115},
        {"book": "fanduel", "market": "total", "player": None, "side": "Over", "line": 45.5, "american": -110},
        {"book": "fanduel", "market": "total", "player": None, "side": "Under", "line": 45.5, "american": -110},
        {"book": "draftkings", "market": "total", "player": None, "side": "Over", "line": 45.5, "american": -108},
        {"book": "draftkings", "market": "total", "player": None, "side": "Under", "line": 45.5, "american": -112},
    ]
    for team, who in ((a, f"Example WR {a}"), (b, f"Example WR {b}")):
        rows += [
            {"book": "fanduel", "market": "receiving_yards", "player": who, "side": "Over", "line": 50.5, "american": -110},
            {"book": "fanduel", "market": "receiving_yards", "player": who, "side": "Under", "line": 50.5, "american": -110},
            {"book": "draftkings", "market": "receiving_yards", "player": who, "side": "Over", "line": 50.5, "american": 100},
            {"book": "draftkings", "market": "receiving_yards", "player": who, "side": "Under", "line": 50.5, "american": -120},
            {"book": "betmgm", "market": "receiving_yards", "player": who, "side": "Over", "line": 50.5, "american": -115},
            {"book": "betmgm", "market": "receiving_yards", "player": who, "side": "Under", "line": 50.5, "american": -105},
            {"book": "fanduel", "market": "alt_receiving_yards", "player": who, "side": "Over", "line": 39.5, "american": -250},
        ]
    return {"game_id": g, "retrieved_utc": "EXAMPLE", "source": EXAMPLE_NOTE, "rows": rows}


def example_board():
    games = [(f"EX_{i}_A{i}_B{i}", f"A{i}", f"B{i}") for i in range(1, 6)]
    return [_rows(*g) for g in games], games


def example_slate():
    _, games = example_board()
    gates = {"three_of_four": True, "current_qb": True}
    cands = []
    for g, a, b in games:
        for team in (a, b):
            cands.append({"game_id": g, "kind": "prop", "player": f"Example WR {team}", "team": team, "position": "WR",
                          "role": "R1", "market": "receiving_yards", "side": "over", "line": 50.5, "median": 58.0,
                          "p_hit": 0.62, "gates": gates, "flags": [], "alts": [{"line": 39.5, "p_hit": 0.80}]})
    g, a, b = games[0]
    cands += [
        {"game_id": g, "kind": "prop", "player": "Example QB", "team": a, "position": "QB", "role": "QB1", "market": "passing_yards",
         "side": "over", "line": 230.5, "p_hit": 0.7, "gates": gates},
        {"game_id": g, "kind": "prop", "player": "Example RB", "team": a, "position": "RB", "role": "RB1", "market": "rushing_yards",
         "side": "over", "line": 60.5, "p_hit": 0.7, "carry_share": 0.42, "gates": gates},
        {"game_id": g, "kind": "prop", "player": "Example WR Suspect", "team": b, "position": "WR", "role": "R2",
         "market": "receiving_yards", "side": "over", "line": 40.5, "median": 60.0, "p_hit": 0.8, "gates": gates},
        {"game_id": g, "kind": "prop", "player": "Example WR NoGate", "team": b, "position": "WR", "role": "R2",
         "market": "receiving_yards", "side": "over", "line": 40.5, "median": 45.0, "p_hit": 0.6, "gates": {"current_qb": True}},
    ]
    return {"slate": "EXAMPLE", "as_of": "2026-12-20", "pulled_et": "EXAMPLE", "example_data": True, "candidates": cands}
