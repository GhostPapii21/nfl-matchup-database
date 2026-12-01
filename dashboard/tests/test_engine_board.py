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
