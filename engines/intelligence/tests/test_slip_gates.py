"""Eligibility, exposure, substitution and the generators."""
import copy as cp
import itertools
import json

import pytest

from engines.intelligence import contract as C, pipeline
from engines.intelligence.contract import After as A
from engines.intelligence.tests.conftest import GAME
from rico_slips import eligibility as E, exposure as X

GOOD = {"side": "over", "certification": {"status": "CERTIFIED", "critical": False, "available": True}, "opportunity": {"sufficient": True, "chance_of_needed_volume": .7}, "requirement": {"realistic": True, "efficiency_vs_usual": 1.0},
        "resilience": {"fragile": False}, "pricing": {"calibration_status": "VALIDATED", "age_hours": 1, "estimate_minus_break_even": .05}, "exposure": {"reason_codes": [], "status": "OK"},
        "simulations": {"independent_methods": 3, "agree": True}, "coaching": {"conflict": False, "status": "OK"}, "history": {"contradicts": False, "status": "OK"}}


def ev(**k):
    e = cp.deepcopy(GOOD)
    for path, v in k.items():
        a, b = path.split("__")
        e[a][b] = v
    return e


def pick(i, player="A", market="rec_yds", side="over", team="HOU", **k):
    return {"pick_id": i, "game_id": GAME, "team": team, "player_id": player, "player": player, "market": market, "side": side, "line": 50.5, "quarterback": f"{team} QB", **k}


def test_only_a_pick_that_passes_everything_is_eligible():
    assert E.evaluate(ev())["status"] == "ELIGIBLE"


@pytest.mark.parametrize("change,code,status", [
    ({"certification__status": "PROVISIONAL"}, "PROJECTION_NOT_CERTIFIED", "BLOCKED"), ({"pricing__calibration_status": "UNCALIBRATED"}, "UNVALIDATED_PROBABILITY", "BLOCKED"), ({"pricing__age_hours": 7}, "STALE_PRICE", "BLOCKED"),
    ({"simulations__independent_methods": 2}, "MISSING_SIMULATION", "BLOCKED"), ({"certification__available": False}, "PLAYER_UNAVAILABLE", "BLOCKED"), ({"certification__critical": True}, "MISSING_EVIDENCE", "BLOCKED"),
    ({"opportunity__sufficient": False}, "INSUFFICIENT_OPPORTUNITY", "REJECTED"), ({"requirement__realistic": False}, "UNREALISTIC_PRODUCTION_REQUIREMENT", "REJECTED"), ({"requirement__efficiency_vs_usual": 1.4}, "UNSUPPORTED_EFFICIENCY", "REJECTED"),
    ({"resilience__fragile": True}, "FRAGILE_GAME_SCRIPT", "REJECTED"), ({"simulations__agree": False}, "ENGINE_DISAGREEMENT", "REJECTED"), ({"pricing__estimate_minus_break_even": -.01}, "PRICE_WORSE_THAN_ESTIMATE", "REJECTED"),
    ({"coaching__conflict": True}, "COACHING_CONFLICT", "REVIEW_REQUIRED"), ({"history__contradicts": True}, "HISTORICAL_CONTRADICTION", "REVIEW_REQUIRED"), ({"exposure__reason_codes": ["CORRELATED_FAILURE_RISK"]}, "CORRELATED_FAILURE_RISK", "REVIEW_REQUIRED")])
def test_each_gate_stops_a_pick_on_its_own(change, code, status):
    d = E.evaluate(ev(**change))
    assert d["status"] == status and d["reason_codes"] == [code]


@pytest.mark.parametrize("name", [k for k in E.REQUIRED])
def test_a_missing_input_blocks(name):
    e = ev()
    e[name] = None
    assert E.evaluate(e)["status"] == "BLOCKED"


def test_a_good_matchup_and_a_high_score_cannot_override_volume():
    e = ev(opportunity__sufficient=False)
    e["score"], e["matchup"] = 1.0, "weakest defense in the league"
    assert E.evaluate(e)["status"] == "REJECTED"


def test_the_same_player_twice_is_flagged():
    x = X.analyze([pick("1"), pick("2", market="receptions")])
    assert "REPEATED_PLAYER_EXPOSURE" in x["reason_codes"]["2"] and "1" not in x["reason_codes"]


def test_two_players_with_one_failure_mechanism_are_flagged():
    x = X.analyze([pick("1", "Receiver"), pick("2", "Quarterback", "pass_yds")])
    s = next(s for s in x["shared_assumptions"] if s["kind"] == "QUARTERBACK")
    assert s["different_players"] and s["players"] == ["Quarterback", "Receiver"]
    assert "SHARED_OPPORTUNITY_EXPOSURE" in x["reason_codes"]["2"]


def test_exposure_counts_across_tickets_already_held():
    x = X.analyze([pick("1", "Receiver"), pick("2", "Other")], tickets={"slip A": ["1"], "slip B": ["2"]})
    assert next(s for s in x["shared_assumptions"] if s["kind"] == "OPPORTUNITY")["tickets"] == ["slip A", "slip B"]


def test_contradictory_scripts_are_found():
    x = X.analyze([pick("1", needs_script="HOU leading by 8"), pick("2", "B", team="PHI", needs_script="PHI leading by 8")])
    assert "CONFLICTING_GAME_SCRIPT" in x["reason_codes"]["2"] and any(c["kind"] == "GAME_SCRIPT" for c in x["conflicts"])


def test_a_new_name_with_the_old_risk_is_not_a_replacement():
    assert X.same_failure(pick("1"), pick("2", "B"))
    assert not X.same_failure(pick("1"), pick("2", "B", "rush_yds", team="PHI"))


def test_exposure_never_changes_a_forecast():
    p = pick("1") | {"mean": 61.2}
    X.analyze([p, pick("2", market="receptions")])
    assert p["mean"] == 61.2


def test_the_generator_may_return_nothing_and_never_uses_a_rejected_pick(full_run):
    ds = pipeline.stage_data(full_run, A.ELIGIBILITY)["decisions"]
    assert ds and not any(d["status"] == "ELIGIBLE" for d in ds)
    assert E.generate(ds) == {"result": "ABSTAINED", "tickets": [], "why": "no pick passed every gate"}
    ok = dict(ds[0], status="ELIGIBLE", reason_codes=[])
    legs = list(itertools.chain(*(t["legs"] for t in E.generate([ok, *ds[1:]])["tickets"])))
    assert legs == [ok["pick_id"]]


def test_every_judged_pick_is_kept_with_its_reasons(full_run):
    e = pipeline.stage_data(full_run, A.ELIGIBILITY)
    assert sum(e["status_counts"].values()) == len(e["decisions"]) and all(d["reason_codes"] for d in e["decisions"])


def test_a_replacement_runs_every_gate(full_run):
    e = pipeline.stage_data(full_run, A.ELIGIBILITY)
    by = {d["pick_id"]: d for d in e["decisions"]}
    assert e["substitutions"]
    for s in e["substitutions"]:
        alt = by[s["alternative"]]
        assert alt["reason_codes"] == s["alternative_failed_gates"] and alt["status"] == s["alternative_status"]
        assert s["decision"] == "ABSTAIN" if alt["status"] != "ELIGIBLE" or s["still_shared"] else s["decision"] == "ACCEPT_ALTERNATIVE"


def test_authorize_refuses_a_changed_or_forged_run(copy):
    assert E.authorize(copy)[0] == []
    p = copy / f"intelligence/stages/{C.SEQUENCE[A.ELIGIBILITY]:02d}_{A.ELIGIBILITY.value}.json"
    d = json.loads(p.read_text())
    d["data"]["decisions"][0]["status"] = "ELIGIBLE"
    p.write_bytes(C.canonical(d))
    with pytest.raises(E.SlipGateError):
        E.authorize(copy)


def test_an_eligible_pick_in_a_run_nobody_published_is_refused(before_run, sims, tmp_path, monkeypatch):
    """Even a self-consistent run that says ELIGIBLE needs the durable copy and complete evidence."""
    import shutil
    from engines.intelligence.tests.conftest import manifest
    run = tmp_path / "x"
    shutil.copytree(before_run, run)
    monkeypatch.setattr(E, "evaluate", lambda e: {"status": "ELIGIBLE", "reason_codes": [], "missing_inputs": [], "failed_gates": [], "passed_gates": [], "score_considered": False})
    pipeline.after(run, json.loads((sims / "result.json").read_text()), sims)
    manifest(run)
    with pytest.raises(E.SlipGateError, match="NOT_IN_REPOSITORY"):
        E.authorize(run)


def test_no_stored_run_means_no_slip(tmp_path):
    good, why = E.latest_authorized(GAME, tmp_path)
    assert good == [] and why.startswith("NO_FULL_INTELLIGENCE_RUN")
    lines, tickets = E.slip_section([GAME], tmp_path)
    assert tickets == [] and "no slip" in "\n".join(lines)


def test_older_generators_can_only_print_authorized_slips(tmp_path, monkeypatch):
    """Both older entry points still run, and neither can call its own stacks a slip."""
    from pathlib import Path
    import rico_slips.generate as G
    import sweetspot.board as B
    root = Path(G.__file__).resolve().parents[1]
    for mod in (G, B):
        assert "slip_section(" in Path(mod.__file__).read_text(), mod.__name__
    import pandas as pd
    legs = pd.DataFrame({"game_id": ["g1", "g2", "g3"], "player": list("abc"), "nk": list("abc"), "market": "rec_yds", "threshold": 40.0, "rung": "main", "confidence": .8, "fd_price": float("nan"), "fd_line": float("nan"), "fd_break_even": float("nan"), "band": "x", "side": "OVER"})
    md = B.to_markdown(legs, {3: B.make_slips(legs, 3, 1)}, .7, E.slip_section(["g1"], tmp_path)[0])
    assert "not slips" in md and "**no slip**" in md and "**Slip 1**" not in md
    assert '"slip_eligible": False' in (root / "tools/sunday_full_breakdown.py").read_text()


def test_rico_generator_runs_end_to_end_and_abstains(tmp_path, capsys):
    import rico_slips.generate as G
    from pathlib import Path
    from rico_slips.common import HERE
    if not (HERE / "data/reads_w13").is_dir():
        pytest.skip("week 13 reads are not in this checkout")
    rc = G.main(["--games", "2026_13_HOU_PIT", "--before", "2026-12-06T17:00:00", "--out", str(tmp_path)])
    if rc != 3:                                    # 3 = recall already refused the game
        assert json.loads((tmp_path / "tickets.json").read_text())["result"] == "ABSTAINED"
        assert "no slip" in (tmp_path / "SLIPS.md").read_text() and "Not a slip" in (tmp_path / "RESEARCH_CANDIDATES.md").read_text()
