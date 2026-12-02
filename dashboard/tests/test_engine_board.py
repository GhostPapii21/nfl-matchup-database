"""Engine feed (engines/board_feed.py) and its board loader (dashboard/engine_board.py)."""
import json
from pathlib import Path

from engines import board_feed as BF
from dashboard import engine_board as EB

ROOT = Path(__file__).resolve().parents[2]
MNF = ROOT / "runs" / "mnf_car_tb_2026-11-30"


def test_p_ge_explicit_thresholds_log_interpolate():
    d = {"p10": 0, "p50": 30, "p90": 70, "p95": 85}
    p = BF.p_ge(d, 90, {80: 0.2, 100: 0.05})
    assert abs(p - 0.1) < 1e-6          # geometric midpoint of 0.2 and 0.05


def test_p_ge_quantiles_and_tail():
    d = {"p05": 0, "p10": 5, "p25": 15, "p50": 30, "p75": 50, "p90": 70, "p95": 80}
    assert abs(BF.p_ge(d, 60) - 0.175) < 1e-9          # halfway between p75 and p90
    assert abs(BF.p_ge(d, 90) - 0.025) < 1e-9          # one p90-p95 width past p95 halves the tail
    assert BF.p_ge(d, -1) == 1.0


def test_mnf_feed_flags_the_backs_and_mcmillan(tmp_path):
    out = BF.build("2026_12_CAR_TB", str(MNF / "sim_v7"), str(MNF / "sp"), str(MNF / "dooe"), str(tmp_path))
    doc = json.loads(Path(out).read_text())
    assert doc["projection_ready"] is False
    flags = {(f["player"], f["market"]): f for f in doc["ceiling_flags"]}
    assert flags[("Bucky Irving", "rush_yds")]["flag"] == "strong"
    assert flags[("Chuba Hubbard", "rush_yds")]["flag"] == "lean"
    assert flags[("Tetairoa McMillan", "rec_yds")]["flag"] == "lean"
    assert ("Jalen Coker", "rec_yds") not in flags     # every engine had him near 6% for 90+
    coker = next(p for p in doc["players"] if p["player"] == "Jalen Coker")
    assert set(coker["markets"]["rec_yds"]) >= {"sim_v7_mc", "spatial", "dooe", "blend_median", "ceiling"}


def test_board_loader(tmp_path):
    BF.build("2026_12_CAR_TB", str(MNF / "sim_v7"), str(MNF / "sp"), str(MNF / "dooe"), str(tmp_path))
    e = EB.load("2026_12_CAR_TB", tmp_path)
    assert e["projection_ready"] is False and e["ceiling_flags"]
    assert all(p["markets"] for p in e["players"])
    assert EB.load("2026_12_XXX_YYY", tmp_path) is None


def test_book_edges_against_lines(tmp_path):
    BF.build("2026_12_CAR_TB", str(MNF / "sim_v7"), str(MNF / "sp"), str(MNF / "dooe"), str(tmp_path))
    e = EB.load("2026_12_CAR_TB", tmp_path)
    side = {"offense": "CAR", "defense": "TB", "watch": {"context": {"defense_explosive_rank": 5, "defense_g80_rank": 9}},
            "opportunity": {"receivers": [{"player": "Jalen Coker", "yards_median": 25.5,
                                           "book_lines": {"receiving_yards": {"fair_line": 45.5, "fair_over": 0.5, "median": 45.5, "books": {"fanduel": 45.5}}}}],
                            "rushers": [{"player": "Chuba Hubbard", "yards_median": 67.7,
                                         "book_lines": {"rushing_yards": {"fair_line": 40.5, "fair_over": 0.5, "median": 40.5, "books": {"fanduel": 40.5}}}}]}}
    EB.attach_book_edges(e, {"CAR_vs_TB": side}, tmp_path)
    by = {x["player"]: x for x in e["book_edges"]}
    assert by["Jalen Coker"]["lean"] is None and by["Jalen Coker"]["engine_over"] < 0.42     # unders not shown (coin flip)
    assert by["Jalen Coker"]["edge"] <= -0.08
    assert by["Chuba Hubbard"]["lean"] is None and by["Chuba Hubbard"]["role_check"]    # 64 vs 40.5: check news
    assert by["Chuba Hubbard"]["defense_explosive_rank"] is None
    assert by["Jalen Coker"]["defense_explosive_rank"] == 5
    assert "q" not in e["players"][0]["markets"][next(iter(e["players"][0]["markets"]))].get("sim_v7_mc", {})


def test_p_over_line_half_yard():
    entry = {"sim_v7_mc": {"q": {"p10": 10, "p25": 20, "p50": 40, "p75": 60, "p90": 80, "p95": 95}},
             "spatial": {"q": {"p10": 10, "p25": 20, "p50": 40, "p75": 60, "p90": 80, "p95": 95}}}
    r = BF.p_over_line(entry, 59.5)          # 60+ yards
    assert abs(r["blend"] - 0.25) < 1e-9
