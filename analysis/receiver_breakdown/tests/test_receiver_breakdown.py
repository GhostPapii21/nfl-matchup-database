"""Receiver breakdown: walk-forward, frozen params, research-only labels, nulls not zeros. Synthetic data, offline."""
from datetime import date

import numpy as np
import pandas as pd
import pytest

from analysis.receiver_breakdown import config as K, core

TEAMS = ["AAA", "BBB", "CCC", "DDD"]


def _src(future_yards=500.0):
    games, stats, pbp = [], [], []
    sched = {1: [("AAA", "BBB"), ("CCC", "DDD")], 2: [("AAA", "CCC"), ("BBB", "DDD")], 3: [("AAA", "DDD"), ("BBB", "CCC")],
             4: [("AAA", "BBB"), ("CCC", "DDD")]}
    pid = 0
    for w, gs in sched.items():
        for a, h in gs:
            gid = f"2026_{w:02d}_{a}_{h}"
            games.append(dict(game_id=gid, season=2026, game_type="REG", week=w, gameday=f"2026-09-{7 * w:02d}", gametime="13:00",
                              away_team=a, home_team=h, spread_line=3.0))
            for team, opp in ((a, h), (h, a)):
                for k, (pos, yds) in enumerate((("WR", 80.0 + w), ("WR", 40.0), ("TE", 30.0))):
                    y = future_yards if (w == 4) else yds
                    stats.append(dict(player_id=f"{team}-{k}", player_display_name=f"{team} Player{k}", position=pos, season=2026,
                                      season_type="REG", game_id=gid, week=w, team=team, opponent_team=opp, targets=6 - k,
                                      receiving_yards=y, target_share=0.25 - 0.05 * k))
                    for j in range(6 - k):
                        pid += 1
                        pbp.append(dict(season_type="REG", game_id=gid, play_id=pid, week=w, posteam=team, defteam=opp, qb_dropback=1,
                                        passer_player_id=f"{team}-QB", passer_player_name=f"{team[0]}.QB", qb_hit=int(j == 0), sack=0,
                                        pass_attempt=1, rush_attempt=0, receiver_player_id=f"{team}-{k}", receiving_yards=y / (6 - k),
                                        complete_pass=1, pass_location=["left", "middle", "right"][j % 3], air_yards=float(5 + j * 4),
                                        epa=0.1, passing_yards=y / (6 - k), shotgun=1))
    return {"games": pd.DataFrame(games), "stats": pd.DataFrame(stats), "pbp": pd.DataFrame(pbp), "snaps": None, "ftn": None,
            "pfr_def": None, "injuries": None, "ngs_rec": None, "_sources": {}}


def _rows(src, gid="2026_04_AAA_BBB", cutoff=date(2026, 9, 28)):
    rows, meta = core.build_game(gid, cutoff, src)
    return {r["player_id"]: r for r in rows}, meta


def test_frozen_parameters_match_backtest():
    assert (K.WINDOW, K.MIN_PRIOR, K.TIER_A_MIN, K.TIER_B_MIN, K.PSEUDO_G) == (6, 2, 1.00, 0.60, 4)
    assert K.REFS == {"WR": (0.20, 60.0, 0.85), "TE": (0.15, 40.0, 0.70)}
    assert K.COEF_UP == {"A": 0.20, "B": 0.10, "C": 0.05} and K.COEF_DN == {"A": 0.10, "B": 0.05, "C": 0.00}
    assert (K.FCAP, K.WIDEN, K.GAP_YDS, K.Q_LO, K.Q_HI, K.MIN_FULL, K.DISP_CONST) == ((0.85, 1.20), 1.5, 10.0, 20, 80, 5, 10.0)


def test_walk_forward_ignores_target_week_and_later():
    a, _ = _rows(_src(future_yards=500.0))
    b, _ = _rows(_src(future_yards=0.0))
    r = a["AAA-0"]
    assert r["proj_plain_median"] == 82.0                    # median of weeks 1-3 (81, 82, 83); week 4 never used
    assert r["proj_plain_median"] == b["AAA-0"]["proj_plain_median"]
    assert r["n_prior_games"] == 3


def test_cutoff_date_excludes_earlier_week_games_on_or_after_cutoff():
    a, meta = _rows(_src(), cutoff=date(2026, 9, 21))       # week 3 is played 2026-09-21 -> excluded
    assert meta["prior_weeks_max"] == 2 and a["AAA-0"]["n_prior_games"] == 2


def test_tier_and_factor_follow_frozen_formula():
    a, _ = _rows(_src())
    r = a["AAA-0"]
    idx = np.mean([min(0.25 / 0.20, 1.5), min(82.0 / 60.0, 1.5)])      # no snaps file -> two components
    assert r["tier_volume_index"] == pytest.approx(idx, abs=1e-3) and r["tier"] == "A"
    assert "snap_share_unmatched" in r["data_flags"]
    assert K.FCAP[0] <= r["proj_tier_factor"] <= K.FCAP[1]


def test_research_labels_and_honest_nulls():
    a, meta = _rows(_src())
    assert meta["projection_ready"] is False and "NOT A PICK" in meta["label"]
    for r in a.values():
        assert r["call_label"] == "research_only_not_a_pick"
        assert r["call_research_only"] is None and r["fd_line"] is None and "no_fd_yards_line" in r["data_flags"]   # no lines -> no call
        assert r["route_tree_2026"] is None and r["route_tree_2026_null_reason"]
        assert r["alignment_slot_rate"] is None and r["coverage_play_level_2026"] is None
        assert r["def_pressure_rate"] is None            # no PFR file -> unknown, never 0
        assert r["def_blitz_rate"] is None               # no FTN file -> unknown, never 0
        assert "PROXY" in r["pressure_label"]


def test_call_uses_fd_line_and_gap(tmp_path):
    src = _src()
    lines = tmp_path / "l.csv"
    pd.DataFrame([dict(player="AAA Player0", team="AAA", week=4, rec_yds_line=60.5, book="fanduel"),
                  dict(player="AAA Player1", team="AAA", week=4, rec_yds_line=40.5, book="fanduel")]).to_csv(lines, index=False)
    rows, _ = core.build_game("2026_04_AAA_BBB", date(2026, 9, 28), src, lines_csv=str(lines))
    r = {x["player_id"]: x for x in rows}
    assert r["AAA-0"]["call_research_only"] == "higher_alt"            # ~82 vs 60.5
    assert r["AAA-1"]["call_research_only"] == "agree"
    assert r["AAA-0"]["p_over_line"] is not None and "APPROX" in r["AAA-0"]["dist_source"]


def test_norm_name_and_line_fallback():
    assert core.norm_name("D.J. Moore") == core.norm_name("DJ Moore") == "dj moore"
    assert core.norm_name("Marvin Harrison Jr.") == "marvin harrison"
    assert core.line_for({"josh palmer": {"line": 30.5}}, "Joshua Palmer") == {"line": 30.5}
