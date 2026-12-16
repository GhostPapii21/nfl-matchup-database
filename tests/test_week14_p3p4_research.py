"""Guards for Week 14 Phase 3 (film) and Phase 4 (lessons) research artifacts. Research only."""
import csv, json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P3 = ROOT / "research" / "week14_p3_film"
P4 = ROOT / "research" / "week14_p4_lessons"
GAMES = {"ATL_CLE","BUF_GB","CHI_MIA","DEN_NYJ","HOU_WAS","IND_PHI","KC_CIN","LAC_LV","LA_SF","MIN_NE","NO_CAR","NYG_SEA","PIT_JAX","TB_BAL","TEN_DET"}
REQ = ["game_id","play_id","footage_source","video_timestamp","visible_evidence","inferred_mechanism","verification_status","limitations"]


def _rows(p):
    with open(p, newline="") as f:
        return list(csv.DictReader(f))


def test_manifest_covers_all_games_and_never_claims_continuous():
    m = _rows(P3 / "footage_manifest_wk14.csv")
    assert {r["game_id"][8:] for r in m} == GAMES
    for r in m:
        assert r["continuous_full_game"] == "no"
        assert r["footage_status"] == "sampled_frames_from_official_highlight_reel"
        assert "highlight" in r["source_page"]


def test_observations_have_required_fields_and_no_verified_coverage():
    rows = _rows(P3 / "film_observations_wk14.csv")
    assert len(rows) > 0
    for r in rows:
        for k in REQ:
            assert k in r
        assert r["game_id"] and r["play_id"] and r["footage_source"] and r["video_timestamp"]
        assert r["coverage_assignment"] == "not_determinable_from_highlight_reel"
        assert "validated" not in r["verification_status"]
        if "tactical" in r["verification_status"]:
            assert "unverified" in r["verification_status"]


def test_shell_claims_require_deep_area_in_frame():
    for r in _rows(P3 / "film_observations_wk14.csv"):
        ev = r["visible_evidence"]
        if "shell=" in ev and "unclear" not in ev.split("shell=")[1].split(";")[0]:
            # only allowed when the model said the deep area was fully in frame -> downgraded otherwise
            assert "(deep area out of frame)" not in ev


def test_qa_flags():
    qa = json.loads((P3 / "film_qa_wk14.json").read_text())
    assert qa["research_only"] is True and qa["validated"] is False
    assert qa["projection_ready"] is False and qa["production_weight"] == 0.0
    assert qa["alignment_checked"] >= qa["alignment_agree"] > 0


def test_ten_questions_per_game():
    rows = _rows(P4 / "ten_questions_wk14.csv")
    by = {}
    for r in rows:
        by.setdefault(r["game_id"][8:], set()).add(int(r["question_no"]))
        assert float(r["production_weight"]) == 0.0
        assert r["validated"] == "False"
        assert r["answer"].strip()
    assert set(by) == GAMES
    assert all(v == set(range(1, 11)) for v in by.values())


def test_candidate_lessons_zero_weight_and_not_memory():
    rows = _rows(P4 / "candidate_lessons_wk14.csv")
    assert {r["type"] for r in rows} <= {"verified_observation", "hypothesis"}
    for r in rows:
        assert float(r["production_weight"]) == 0.0
        assert r["validated"] == "False"
        assert r["write_to_permanent_memory"] == "False"
        assert r["ghost6_review_required"] == "True"
    s = json.loads((P4 / "summary.json").read_text())
    assert s["validated_predictive_mechanisms"] == 0
    assert s["learning_complete_games"] == 0
    assert s["projection_ready"] is False
