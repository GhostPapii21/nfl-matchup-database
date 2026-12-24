import json

import numpy as np
import pandas as pd
import pytest

from engines.coverage_map import attach as A
from engines.coverage_map import build as B
from engines.coverage_map import carryforward as C
from engines.coverage_map import model as M
from engines.coverage_map import plug as P
from engines.coverage_map import postgame as G
from ghost6 import intake


def test_split_needs_enough_plays_on_both_sides():
    g = pd.DataFrame({"epa": [1.0] * 8 + [0.0] * 8})
    on = pd.Series([True] * 8 + [False] * 8)
    assert G.split(g, on) == {"n": [8, 8], "epa": [1.0, 0.0], "gap": 1.0}
    assert G.split(g, pd.Series([True] * 7 + [False] * 9)) is None


def _zones(**hit):
    return {z: {"tgt": 0, "rec": 0, "yds": 0, "exp": 10.0} | hit.get(z, {}) for z in M.ZONES}


def test_findings_need_volume_and_say_where_they_came_from():
    rec = [{"pid": "1", "name": "Open Guy", "tgt": 6, "yds": 20, "base": 60.0, "open": True, "sep": 4.5, "left": 40, "drops": 1}]
    F = G.findings("DEF", "OFF", _zones(deep_left={"tgt": 3, "yds": 35}, deep_right={"tgt": 2, "yds": 90}), rec, [], {}, None, [], None)
    assert [f["kind"] for f in F] == ["zone_leak", "open_not_paid", "left_on_field"]
    assert F[0]["zone"] == "deep_left" and F[1]["seen_in"] == "Next Gen Stats" and "with 1 drop." in F[2]["text"]
    early = {z: v | {"exp": None} for z, v in _zones(deep_left={"tgt": 9, "yds": 200}).items()}
    assert G.findings("DEF", "OFF", early, [], [], {}, None, [], None) == []      # nothing was expected yet, so nothing can beat it


def _season():
    rows = []
    for w in range(1, 8):
        for d, y in (("AAA", 10), ("BBB", 10 if w < 7 else 500)):
            rows.append(dict(season_type="REG", week=w, game_id=f"{w}{d}", posteam="OFF", defteam=d, pass_attempt=1, sack=0, air_yards=5,
                             pass_location="left", receiver_player_id="w1", receiving_yards=y, complete_pass=1, touchdown=0, rush_attempt=0,
                             rusher_player_id=None, rushing_yards=None, two_point_attempt=0))
    return pd.DataFrame(rows)


def test_expectation_uses_earlier_weeks_only():
    p = _season()
    S = {"pbp": p, "q": M.targets(p, {"w1": "WR"}), "osnaps": pd.DataFrame({"receiver_player_id": ["w1"] * 7, "week": range(1, 8), "offense_pct": 0.9})}
    assert G.prior_to(S, 3) is None
    k = G.prior_to(S, 7)
    assert k["dz_all"].loc[("BBB", "short_left"), "yds_pg"] == 10 and k["lg"]["short_left"] == 10 and k["rec"].yds["w1"] == 20      # both games that week, and never week 7


def test_notes_pass_the_intake_rules_and_do_not_churn(tmp_path, monkeypatch):
    monkeypatch.setattr(G, "NOTES", tmp_path / "notes.json")
    f = {"kind": "zone_leak", "zone": "deep_left", "text": "leak", "n": 3}
    R = [{"def": "KC", "off": "NE", "week": w, "findings": [f]} for w in (1, 2, 3, 4)]
    G.write_notes(R, "Not tested.", "2026-01-01T00:00:00Z")
    first = G.NOTES.read_text()
    G.write_notes(R, "Not tested.", "2026-01-02T00:00:00Z")
    assert G.NOTES.read_text() == first
    d = json.loads(first)
    n = d["notes"][0]
    assert d["schema_version"] == "research_intake_reconciled_v1" and d["numerical_weight"] == 0 and n["status"] == "research_only"
    assert "deep left (3 of 3)" in n["claim"] and "weeks 2, 3, 4" in n["claim"]
    assert str(G.ROOT / "research/learning_memory/research_intake/coverage_map_recent_games.json").endswith(intake.RECONCILED_INTAKES[-1])


def test_carry_forward_calls_noise_noise_and_signal_signal():
    r = np.random.default_rng(1)
    base = pd.DataFrame({"season": np.repeat([2024, 2025, 2026], 1000), "cl": np.tile(np.arange(100), 30).astype(str), "x": r.integers(0, 2, 3000)})
    assert not C.test(base.assign(y=r.normal(0, 10, 3000)), flag=True)["repeats"]
    s = C.test(base.assign(y=r.normal(0, 10, 3000) + 4 * base.x), flag=True)
    assert s["repeats"] and s["ci99"][0] < 4 < s["ci99"][1]


def test_a_failed_map_is_written_into_the_packet(tmp_path, monkeypatch):
    d = tmp_path / "2026_15_NE_KC"
    d.mkdir()
    (d / "brief.md").write_text("# b\n\n## Phase ledger\n")
    (d / "packet.json").write_text('{"a": 1}')
    def down(*a): raise OSError("feed down")
    monkeypatch.setattr(A.MAP, "fetch", down)
    assert A.attach([d.name], tmp_path) is False
    assert A.attach([d.name], tmp_path) is False                      # a second run replaces the section instead of stacking it
    b = (d / "brief.md").read_text()
    assert b.count("## Coverage map") == 1 and "NOT AVAILABLE" in b and b.index("## Coverage map") < b.index("## Phase ledger")
    assert json.loads((d / "packet.json").read_text())["coverage_map"]["status"] == "UNAVAILABLE"


def test_spot_is_filled_by_who_played_when_the_listed_man_sat():
    chart = pd.DataFrame([dict(team="KC", pos_grp="Base 4-3 D", pos_slot=i, pos_abb=a, pos_rank=1, gsis_id=a, player_name=f"{a} One")
                          for i, a in enumerate(("LDE", "SLB", "LCB"))])
    D = B.defense_side("KC", chart[chart.pos_abb != "SLB"], {}, pd.DataFrame(), {}, chart=chart, spare=[("c9", "Corner Nine", "CB"), ("b9", "Backer Nine", "LB")])
    assert {k: p["name"] for k, p in D["players"].items()} == {"LDE": "LDE One", "SLB": "Backer Nine", "LCB": "LCB One"}
    with pytest.raises(P.PlugError):
        B.defense_side("KC", chart, {}, pd.DataFrame(), {"XX": ("a", "A B")})
