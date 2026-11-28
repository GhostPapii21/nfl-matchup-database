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
