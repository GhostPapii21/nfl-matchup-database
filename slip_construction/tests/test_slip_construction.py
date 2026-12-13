import json
import os
from pathlib import Path

import pytest

from slip_construction import audit, generator, lessons
from slip_construction.common import guard_output, ROOT
from slip_construction.correlation import default_conflicts


def L(player, market, thr, result, median=None, p=None, side="over", team="A", game="G1", **k):
    return audit._leg(player=player, market=market, threshold=thr, result=result, median=median, p_hit=p,
                      side=side, team=team, game=game, **k)


def S(sid, legs, status="lost", date="2026-12-01", n=None):
    st, how = audit._slip_status(status, legs)
    return dict(slip_id=sid, source="test", date=date, legs_declared=n or len(legs), legs=legs, odds=500,
                stake=1, boost=None, timing="pregame", status=st, status_basis=how)


def by_id(recs):
    return {r["slip_id"]: r for r in recs}


def test_over_reach_and_projection_miss():
    a = S("a", [L("x", "rec_yds", 60, "miss", median=40), L("y", "rec_yds", 20, "hit", median=40)])
    b = S("b", [L("x2", "rec_yds", 30, "miss", median=40), L("y2", "rec_yds", 20, "hit", median=40)])
    r = by_id(audit.classify([a, b]))
    assert r["a"]["primary"] == "over_reach_vs_projection"
    assert r["b"]["primary"] == "projection_miss"


def test_leg_bloat_needs_low_conviction_and_complete_list():
    legs = [L(f"p{i}", "rec_yds", 10, "hit", median=40, p=0.8) for i in range(5)] + [L("w", "td_anytime", 1, "miss", p=0.55)]
    r = audit.classify([S("s", legs)])[0]
    assert "leg_bloat" in r["buckets"]
    legs2 = [L(f"p{i}", "rec_yds", 10, "hit", median=40) for i in range(5)] + [L("w", "rec_yds", 30, "miss")]
    r2 = audit.classify([S("s2", legs2)])[0]
    assert "leg_bloat_candidate" in r2["evidence"] and r2["primary"] == "insufficient_projection_data"


def test_redundant_exposure_same_rung_and_player_market():
    s1 = S("1", [L("h", "rec_yds", 25, "miss", median=31), L("k", "rec_yds", 10, "hit", median=31)])
    s2 = S("2", [L("h", "rec_yds", 25, "miss", median=31)])
    recs = by_id(audit.classify([s1, s2]))
    assert "redundant_exposure" in recs["1"]["buckets"]
    s3 = [S(str(i), [L("st", "rush_rec_yds", 40 + i, "miss", median=30)]) for i in range(3)]
    assert all("redundant_exposure" in r["buckets"] for r in audit.classify(s3))


def test_game_script_conflict_and_under_cushion():
    legs = [L("u", "game_under", 40.5, "hit", side="under", team="G", total=44.0),
            L("a", "rec_yds", 50, "miss", median=60), L("b", "rec_yds", 40, "hit", median=60)]
    assert "game_script_conflict" in audit.classify([S("c", legs)])[0]["buckets"]
    legs[0] = L("u", "game_under", 53.5, "hit", side="under", team="G", total=39.5)
    assert "game_script_conflict" not in audit.classify([S("c", legs)])[0]["buckets"]


def test_unknown_projection_is_not_zero():
    r = audit.classify([S("u", [L("z", "rec_yds", 30, "miss")])])[0]
    assert r["primary"] == "insufficient_projection_data"
    assert r["evidence"]["missed_legs"][0]["median"] is None


def test_report_leg_counts_and_cushion_have_n(tmp_path):
    slips = [S("w1", [L("a", "rec_yds", 20, "hit", median=40)], status="won"),
             S("l2", [L("a", "rec_yds", 50, "miss", median=40), L("b", "rec_yds", 38, "hit", median=40)]),
             S("w5", [L(f"p{i}", "rec_yds", 10, "hit", median=40) for i in range(5)], status="won")]
    rep = audit.build_report(slips, audit.classify(slips), [])
    assert rep["hit_rate_by_leg_count"]["1"] == {"hit": 1, "n": 1, "rate": 1.0, "wilson95": rep["hit_rate_by_leg_count"]["1"]["wilson95"]}
    assert rep["hit_rate_by_leg_count"]["2"]["n"] == 1 and rep["hit_rate_by_leg_count"]["5+"]["n"] == 1
    assert rep["hit_rate_by_leg_count"]["3"]["rate"] == "unknown"
    assert rep["leg_hit_rate_by_cushion"]["pregame:floor"]["n"] == 6
    assert rep["leg_hit_rate_by_cushion"]["pregame:ceiling"]["n"] == 1


def test_real_data_audit_runs(tmp_path):
    rep = audit.run(None, tmp_path, "t")
    assert rep["slips"]["n"] > 0 and (tmp_path / "t.md").exists()
    fd = [s for s in rep["sources"] if "settled_fd_20261210" in s["path"]]
    assert fd and fd[0]["rows"] == 6
    assert any("passing_yards" in f for v in rep["rule_violations"] for f in v["flags"])


# ------------------------------------------------------------- generator
def cand(**k):
    base = dict(player="P", team="A", position="WR", game="G1", market="rec_yds", side="over", line=40.5,
                odds=-110, median=60, p_hit=0.70, alts=[], flags=[])
    base.update(k)
    return base


def slate(cands, total=45.0, spread=None, fav=None):
    return {"slate": "t", "games": [{"game": "G1", "total": total, "spread": spread, "favorite": fav}], "candidates": cands}


def test_generator_bans_passing_yards_and_low_carry_share():
    out = generator.build(slate([cand(player="QB", position="QB", market="pass_yds"),
                                 cand(player="RB1", position="RB", market="rush_yds", carry_share=0.45),
                                 cand(player="RB2", position="RB", market="rush_yds", carry_share=None)]))
    reasons = {e["player"]: e["reason"] for e in out["excluded"]}
    assert "banned market" in reasons["QB"]
    assert "45%" in reasons["RB1"] and "unknown" in reasons["RB2"]
    assert not any(l["market"] == "pass_yds" for s in out["slips"] for l in s["legs"])


def test_generator_script_conflict_excluded():
    out = generator.build(slate([cand(player="RBd", position="RB", market="rush_yds", carry_share=0.7, team="B")],
                                spread=9.5, fav="A"))
    assert "game-script conflict" in out["excluded"][0]["reason"]


def test_generator_builds_singles_sgp_and_capped_ceiling():
    cs = [cand(player=f"W{i}", line=40.5, p_hit=0.68 - i * 0.01, alts=[{"line": 80.5, "odds": 400, "p_hit": 0.3}])
          for i in range(3)]
    out = generator.build(slate(cs))
    types = [s["type"] for s in out["slips"]]
    assert "single" in types and "pair" in types and "sgp3" in types and "ceiling" in types
    c = next(s for s in out["slips"] if s["type"] == "ceiling")
    assert "HIGH VARIANCE" in c["label"] and c["stake_units_shadow"] <= generator.GEN["ceiling_stake_cap_units"]
    s3 = next(s for s in out["slips"] if s["type"] == "sgp3")
    assert abs(s3["combined_p"] - 0.68 * 0.67 * 0.66) < 1e-3 and "independence" in s3["correlation_note"]
    md = generator.to_markdown(out)
    assert "Excluded legs" in md and "break-even" in md


def test_generator_correlation_hooks_are_pluggable():
    cs = [cand(player=f"W{i}") for i in range(3)]
    out = generator.build(slate(cs), joint_fn=lambda legs, c: (0.5, "custom"), conflicts_fn=lambda legs, c: ["nope"] if len(legs) > 1 else [])
    assert all(s["type"] == "single" for s in out["slips"])
    assert all(s["correlation_note"] == "custom" for s in out["slips"])
    assert default_conflicts([cand(player="X", side="over"), cand(player="X", side="under")], {})


def test_quantile_interpolation_unknown_beyond_tail():
    c = {"p10": 10, "median": 40, "p90": 80}
    assert generator.p_from_quantiles(c, 40) == pytest.approx(0.5)
    assert generator.p_from_quantiles(c, 90) is None


def test_shadow_guard_blocks_production_paths(tmp_path):
    with pytest.raises(RuntimeError):
        guard_output(ROOT / "pregame" / "x")
    with pytest.raises(RuntimeError):
        guard_output(ROOT / "slips" / "out")
    assert guard_output(tmp_path)


# ------------------------------------------------------------- lessons / loop
def test_lessons_chronology_and_quarantine():
    early = S("e", [L("a", "rec_yds", 50, "miss", median=40)], date="2026-11-01")
    late = S("l", [L("a", "rec_yds", 20, "hit", median=40)], status="won", date="2026-12-01")
    ls = lessons.build_lessons([early, late], "2026-11-15")
    assert ls and all(l["status"] == "quarantined" and l["evidence_as_of"] < l["as_of"] for l in ls)
    assert all(l["train_slips_n"] == 1 and l["projection_weights_touched"] is False for l in ls)
    assert lessons.build_lessons([early, late], "2026-11-01") == []


def test_cycle_step_keeps_projection_weights_byte_identical(tmp_path):
    before = lessons.protected_hashes()
    assert before, "protected projection files should exist"
    res = lessons.cycle_step("2026-12-11", runner=lambda d: lessons.run(d, tmp_path))
    assert res["protected_files_unchanged"] and lessons.protected_hashes() == before


def test_cycle_step_fails_on_weight_mutation(tmp_path):
    root = tmp_path
    (root / "engines").mkdir()
    f = root / "engines" / "w.json"
    f.write_text("{}")
    def bad(_):
        f.write_text('{"w": 1}')
        return {}
    with pytest.raises(RuntimeError, match="SLIP_CONSTRUCTION_WEIGHT_MUTATION"):
        lessons.cycle_step("2026-12-11", runner=bad, root=root)


def test_learning_cycle_step_optional(monkeypatch):
    import tools.run_learning_cycle as m
    monkeypatch.delenv("SLIP_CONSTRUCTION_LESSONS", raising=False)
    assert m.slip_construction_step()["status"] == "SKIPPED_OPTIONAL"
