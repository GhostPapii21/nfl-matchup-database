import json
import os
import tempfile
from pathlib import Path

import jsonschema
import numpy as np
import pandas as pd
import pytest

from analytics.week_intel import build, data, lessons, players, quarters, team

HERE = Path(__file__).resolve().parents[1]
SCHEMA = json.loads((HERE / "output_contract.schema.json").read_text())


# ---------------------------------------------------------------- pure math
def test_ats_and_ou_flags_handle_pushes_and_missing_lines():
    margin = pd.Series([7, 3, -2, 10])
    spread = pd.Series([-3.0, -3.0, 2.5, np.nan])     # team's own line
    assert team.ats_flags(margin, spread).tolist()[:3] == [1, 0, 1]
    assert np.isnan(team.ats_flags(margin, spread).iloc[3])
    tot = pd.Series([44, 41, 50])
    line = pd.Series([44.0, 43.5, np.nan])
    f = team.ou_flags(tot, line)
    assert f.iloc[0] == 0 and f.iloc[1] == -1 and np.isnan(f.iloc[2])


def test_half_line_rounds_to_half_point_symmetrically():
    assert quarters.half_line(-7.0) == -3.5
    assert quarters.half_line(7.0) == 3.5
    assert quarters.half_line(44.0) == 22.0
    assert quarters.half_line(None) is None


def _toy_team_games():
    k = pd.Timestamp("2026-10-01T17:00Z")
    rows = []
    for i, (pf, pa, sp, tl) in enumerate([(24, 17, -3.0, 44.0), (10, 20, 2.5, 41.0), (27, 27, 0.0, 47.5)]):
        rows.append({"game_id": f"2026_0{i+1}_AAA_BBB", "season": 2026, "week": i + 1, "game_type": "REG",
                     "kickoff_ts": k + pd.Timedelta(days=7 * i), "avail_ts": k + pd.Timedelta(days=7 * i, hours=4, minutes=30),
                     "team": "AAA", "opp": "BBB", "is_home": i % 2 == 0, "pf": pf, "pa": pa, "team_spread": sp,
                     "total_line": tl, "margin": pf - pa, "game_total": pf + pa, "adj_off": np.nan, "adj_def": np.nan})
    return pd.DataFrame(rows)


def test_thresholds_are_labeled_hypothetical_and_closing_records_are_not():
    w = _toy_team_games()
    s = team.summarize(w)
    assert s["line_kind"] == "historical_closing_line"
    assert s["ats"] == {"w": 1, "l": 1, "p": 1, "pct": 0.5}
    assert s["ou"] == {"over": 1, "under": 2, "push": 0}  # 41 v 44, 30 v 41, 54 v 47.5
    th = team.thresholds(w, [-6.5], [44.0])
    assert th["line_kind"] == "hypothetical_threshold"
    assert th["spread"][0] == {"team_line": -6.5, "cover": 1, "fail": 2, "push": 0, "n": 3}
    assert th["total"][0] == {"total": 44.0, "over": 1, "under": 2, "push": 0, "n": 3}


def test_second_quarter_is_separate_from_first_half():
    w = _toy_team_games().assign(q1_pf=[7, 0, 3], q1_pa=[0, 3, 7], q2_pf=[3, 7, 14], q2_pa=[10, 0, 7],
                                 q3_pf=[7, 3, 0], q3_pa=[7, 10, 6], q4_pf=[7, 0, 10], q4_pa=[0, 7, 7],
                                 ot_pf=[0, 0, 0], ot_pa=[0, 0, 0], period_source="toy")
    w["h1_pf"], w["h1_pa"] = w.q1_pf + w.q2_pf, w.q1_pa + w.q2_pa
    w["h2_pf"], w["h2_pa"] = w.q3_pf + w.q4_pf, w.q3_pa + w.q4_pa
    w["q2_margin"], w["h1_margin"], w["h2_margin"] = w.q2_pf - w.q2_pa, w.h1_pf - w.h1_pa, w.h2_pf - w.h2_pa
    w["h1_total"], w["has_periods"] = w.h1_pf + w.h1_pa, True
    s = quarters.summarize_periods(w, [-1.5], [21.5])
    assert s["q2"]["pf_pg"] == round(np.mean([3, 7, 14]), 2)
    assert s["first_half"]["pf_pg"] == round(np.mean([10, 7, 17]), 2)
    assert s["q2"]["won"] == {"w": 2, "l": 1, "p": 0, "pct": 0.667}
    assert s["first_half"]["halftime"] == {"w": 2, "l": 0, "p": 1, "pct": 1.0}  # 10-10, 7-3, 17-14
    assert s["first_half_vs_derived_lines"]["line_kind"] == "derived_threshold_not_market"
    assert s["first_half_thresholds"]["line_kind"] == "hypothetical_threshold"


def test_driver_label():
    base = {"games_played": 10, "targets_pg": 5, "carries_pg": 0, "yards_per_opportunity": 8.0,
            "explosive_yards_share": 0.2, "combined_yds_median": 40, "combined_yds_pg": 40}
    vol = dict(base, targets_pg=9, yards_per_opportunity=8.2, combined_yds_pg=74, combined_yds_median=70)
    assert players.driver_label(vol, base)["label"] == "opportunity_driven"
    eff = dict(base, targets_pg=5.2, yards_per_opportunity=13, combined_yds_pg=68, combined_yds_median=60)
    assert players.driver_label(eff, base)["label"] == "efficiency_driven"
    boom = dict(base, explosive_yards_share=0.55, combined_yds_pg=70, combined_yds_median=30)
    assert players.driver_label(boom, base)["label"] == "explosive_play_dependent"
    assert players.driver_label(boom, base)["validated"] is False


# ---------------------------------------------------------------- real data
def test_quarter_scores_reconcile_with_gamebooks_and_finals():
    c = data.quarter_crosscheck()
    assert c["gamebook_vs_pbp_period_rows"] > 1000
    assert c["gamebook_vs_pbp_agree_rate"] == 1.0
    assert c["period_sum_mismatch_rows"] == 0


def test_team_games_exclude_same_day_games_not_yet_final():
    late_kick = data.games().set_index("game_id").loc["2026_15_DAL_LA", "kickoff_ts"]  # 4:25 PM ET
    tg = data.team_games(late_kick, seasons=[2026])
    assert "2026_15_BAL_PIT" not in set(tg.game_id)        # 1 PM game is not final + 4.5h by 4:25
    assert "2026_15_CHI_BUF" in set(tg.game_id)            # Saturday night game is
    assert (tg.avail_ts <= late_kick).all()


def test_player_rebuild_matches_official_gamebooks():
    ctx = players.prepare(data.plays(2026), 2026)
    r = players.reconcile_gamebook(ctx["player_games"])
    assert r["receiving"]["targets_exact_rate"] >= 0.99
    assert r["receiving"]["rec_yds_exact_rate"] >= 0.99
    assert r["rushing"]["carries_exact_rate"] >= 0.99


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("wi")
    rc = build.main(["--week", "15", "--games", "2026_15_BAL_PIT", "2026_15_CHI_BUF", "--out", str(out),
                     "--spread-thresholds", "-3.5", "--total-thresholds", "41.5"])
    return rc, out


def test_build_writes_contract_valid_leak_free_files(built):
    rc, out = built
    assert rc == 0
    slate = json.loads((out / "slate.json").read_text())
    assert slate["all_leakage_pass"]
    ids = {g["game_id"] for g in slate["games"]} | {b["game_id"] for b in slate["blocked_by_recall"]}
    assert ids == {"2026_15_BAL_PIT", "2026_15_CHI_BUF"}
    for g in slate["games"]:
        doc = json.loads((out / g["file"]).read_text())
        jsonschema.validate(doc, SCHEMA)
        assert doc["leakage"]["pass"] and not doc["leakage"]["target_game_used"]
        for tm in doc["teams"].values():
            assert -3.5 in [t["team_line"] for t in tm["scoring"]["thresholds"]["season"]["spread"]]
            for w in tm["scoring"]["windows"].values():
                assert all(gid < doc["game"]["game_id"][:7] + "~" for gid in w.get("games", []))
    assert (out / "team_windows.csv").exists() and (out / "quarter_windows.csv").exists()


def test_chi_buf_saturday_uses_only_games_before_it(built):
    _, out = built
    doc = json.loads((out / "2026_15_CHI_BUF.json").read_text())
    used = doc["teams"]["BUF"]["scoring"]["windows"]["season"]["games"]
    assert "2026_15_CHI_BUF" not in used and all(not g.startswith("2026_15_") for g in used)


# ---------------------------------------------------------------- learning intake
def test_lessons_are_quarantined_and_ingestible(tmp_path, monkeypatch):
    from ghost6 import intake
    from ghost6.memory import MemoryStore
    v = json.loads((HERE.parents[1] / "research" / "week_intel_2026-12-20" / "validation.json").read_text())
    doc = lessons.build(v, "2026-12-20T13:30:00Z")
    assert doc["numerical_weight"] == 0 and doc["forecast_status"] == "research_only"
    ids = [n["id"] for n in doc["notes"]]
    assert len(ids) == len(set(ids))
    for n in doc["notes"]:
        assert n["status"] == "research_only" and n["lesson_id"].startswith("WI-")
        assert n["evidence_class"] in {"confirmed_null_finding", "research_hypothesis", "confirmed_structural_fact"}
    rel = "research/wi_intake.json"
    (tmp_path / "research").mkdir()
    (tmp_path / rel).write_text(json.dumps(doc))
    monkeypatch.setattr(intake, "ROOT", tmp_path)
    monkeypatch.setattr(intake, "RECONCILED_INTAKES", [rel])
    monkeypatch.setattr(intake, "git_last_commit_time", lambda p: "2026-12-20T13:31:00Z")
    store = MemoryStore(tmp_path / "store")
    first = intake.ingest_reconciled_intakes(store)
    again = intake.ingest_reconciled_intakes(store)
    assert first["records_created"] == len(doc["notes"])
    assert again["records_created"] == 0                      # dedupe: identical evidence never stored twice
    rec = store.latest("external_lesson", "intake:wi-over-rate-hot-teams-regress")
    b = rec["body"]
    assert b["numeric_weight"] == 0 and b["activation_status"] == "quarantined"
    assert b["evidence_class"] == "research_hypothesis" and b["lesson_id"].startswith("WI-")
    # Recall is point-in-time on BOTH clocks: availability (13:31Z commit) and when the store learned it
    # (known_by = recorded_at, i.e. now). A fixed 2026-12-20T17:00Z as_of made this test fail once that
    # moment passed, so ask as of one minute from now (both clocks are strict and stored to the second).
    from datetime import datetime, timedelta, timezone
    got = intake.external_lessons_for(store, ["PIT"], (datetime.now(timezone.utc) + timedelta(minutes=1)).isoformat())
    assert any(r["key"] == "intake:wi-ats-last5-streak-null" for r in got)
    early = intake.external_lessons_for(store, ["PIT"], "2026-12-20T13:00:00Z")   # before availability
    assert not early
