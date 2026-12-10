"""Opportunity must alter the upstream event draws, not a post-hoc yards multiplier."""
import numpy as np
from engines.sim_v7.opportunity import opportunity_profiles, allocate_means

def test_board_opportunity_reads_measured_id_shares():
    board={"sides":{"x":{"offense":"NO","opportunity":{"team_pass_attempts":32,
        "receivers":[{"player_id":"wr-a","pos":"WR","inputs":{"target_share_used":.30}}],
        "rushers":[{"player_id":"rb-a","pos":"RB","inputs":{"carry_share_used":.55}}]}}}}
    p=opportunity_profiles(board,"2026-11-24")["NO"]
    assert p["receivers"]["wr-a"]["share"]==.30
    assert p["rushers"]["rb-a"]["share"]==.55
    assert p["team_pass_attempts_reference"]==32
    assert "player_routes_run" in p["unavailable"]

def test_opportunity_increases_target_and_carry_draw_share():
    rng=np.random.default_rng(17)
    base=[(.15,.0025),(.2,.003)]
    ids=["wr-a","wr-b"]
    changed=allocate_means(base,ids,{"wr-a":{"share":.45},"wr-b":{"share":.10}})
    assert changed[0][0]>.15 and changed[1][0]<.2
    # Deterministic seed: genuine event allocation differs when share changes.
    target_count=np.full(2000,30)
    original=rng.binomial(target_count,base[0][0])
    rng=np.random.default_rng(17)
    revised=rng.binomial(target_count,changed[0][0])
    assert revised.mean()>original.mean()
    rush=allocate_means([(.25,.004)],["rb-a"],{"rb-a":{"share":.60}})
    assert rush[0][0]>.25

def test_share_conservation_and_missing_inputs():
    history=[(.45,.01),(.45,.01)]
    clipped=allocate_means(history,["a","b"],{"a":{"share":1},"b":{"share":1}},reserve=.03)
    assert abs(sum(m for m,_ in clipped)-.97)<1e-10
    unchanged=allocate_means(history,["a","b"],{})
    assert unchanged==history
    assert all(v>=0 for v,_ in clipped)

def test_invalid_or_missing_board_shares_not_fabricated():
    board={"sides":{"x":{"offense":"CIN","opportunity":{"receivers":[
        {"player_id":"r1","inputs":{"target_share_used":None}},
        {"player_id":"r2","inputs":{"target_share_used":2}},
        {"player_id":"r3","inputs":{"target_share_used":float("nan")}}]}}}}
    p=opportunity_profiles(board,"2026-11-24")["CIN"]
    assert p["receivers"]=={}


def test_fill_reserve_redistributes_absent_backs_carries():
    # Starter out: the two remaining backs' active-game shares sum to .55, so .43 used to fall into OTHER.
    hist=[(.35,.004),(.20,.003)]
    old=allocate_means(hist,["rb2","rb3"],{},reserve=.02)
    new=allocate_means(hist,["rb2","rb3"],{},reserve=.02,fill_reserve=True)
    assert abs(sum(m for m,_ in old)-.55)<1e-12
    assert abs(sum(m for m,_ in new)-.98)<1e-12          # OTHER keeps exactly the reserve
    assert abs(new[0][0]/new[1][0]-.35/.20)<1e-12        # relative roles preserved
    assert [v for _,v in new]==[v for _,v in old]          # variances untouched


def test_fill_reserve_no_change_when_full_and_caps_single_back():
    full=[(.60,.004),(.45,.003)]
    assert allocate_means(full,["a","b"],{},reserve=.02,fill_reserve=True)==allocate_means(full,["a","b"],{},reserve=.02)
    lone=allocate_means([(.40,.004)],["a"],{},reserve=.02,fill_reserve=True)
    assert lone[0][0]==.95
    assert allocate_means([],[],{},fill_reserve=True)==[]


def test_engine_uses_fill_reserve_for_carries_only():
    import ast
    import inspect
    from engines.sim_v7 import engine as E

    tree = ast.parse(inspect.getsource(E.mc_batch))
    calls = [n for n in ast.walk(tree) if isinstance(n, ast.Call)
             and isinstance(n.func, ast.Attribute) and n.func.attr == "allocate_means"]
    by_input = {ast.unparse(n.args[0]): n for n in calls}
    targets = by_input["_coverage_share_means(ctx, rec_ids, adj)"]
    carries = by_input["_shares(ctx, 'car', 'ra', rush_ids)"]
    v3_carries = by_input["hist"]
    assert len(calls) == len(by_input) == 3
    assert not any(k.arg == "fill_reserve" for k in targets.keywords)
    assert ast.unparse(targets.args[1]) == "rec_ids"
    assert ast.unparse(next(k.value for k in targets.keywords if k.arg == "recent_five")) == "OW.shares(ctx, rec_ids, 'target')"
    assert E.RUSH_FILL_RESERVE is True
    for call, fill in ((carries, "RUSH_FILL_RESERVE"), (v3_carries, "True")):
        assert ast.unparse(call.args[1]) == "rush_ids"
        keywords = {k.arg: ast.unparse(k.value) for k in call.keywords}
        assert keywords["fill_reserve"] == fill and keywords["reserve"] == "0.02"
    guards = [n for n in ast.walk(tree) if isinstance(n, ast.If) and
              ast.unparse(n.test) == "RB_V3 and rush_ids and rb_mask.any()"]
    assert len(guards) == 1
    assert any(v3_carries in ast.walk(statement) for statement in guards[0].body)
