from datetime import datetime, timezone
import hashlib
import json

import numpy as np
import pytest

from dashboard import breakout_radar as board
from engines.breakout_radar import evaluate_player, preview_reallocation

MAIN = {"WR1": {"top_quartile": True, "league_minus_defense_share": .05},
        "TE1": {"top_quartile": True, "league_minus_defense_share": -.02}}


def evaluate(history, **kw):
    return evaluate_player(prior_targets=kw.pop("prior_targets", 3), price_status=kw.pop("price_status", "active"),
                           history=history, defense={"roles": MAIN}, **kw)


def test_market_unknown_is_not_unlisted_and_low_volume_wins():
    assert evaluate({}, price_status="unknown", prior_targets=None)["cohort"] == "unclassified"
    assert evaluate({}, price_status="verified_no_line", prior_targets=None)["cohort"] == "depth"
    assert evaluate({}, prior_targets=3.5)["cohort"] == "primary"
    assert evaluate({}, prior_targets=3.499)["cohort"] == "depth"


def test_trigger_requires_target_suppression_secondary_and_measured_signal():
    h = {"role": "WR2", "personnel_recent_active": True}
    assert evaluate(h)["reallocation_source_roles"] == ["WR1"]
    assert not evaluate({"role": "WR2"})["conditional_reallocation_eligible"]
    assert not evaluate(h | {"role": "WR1"})["conditional_reallocation_eligible"]
    assert not evaluate(h | {"reallocation_from_roles": ["TE1"]})["conditional_reallocation_eligible"]
    assert not evaluate(h, availability="unavailable")["flag"]
    assert not evaluate(h, availability="unknown")["flag"]


def test_depth_efficiency_and_velocity_leave_legacy_mc_as_is():
    p = {"60+": .08, "80+": .02, "100+": .01}
    a = evaluate({"n_prior_games": 4, "recent_targets": 8, "recent_receiving_yards": 73},
                 legacy=p)
    assert a["legacy_mc"] == p and a["production_probabilities_changed"] is False
    assert a["reasons"] == ["efficiency_over_volume"] and not a["conditional_reallocation_eligible"]
    b = evaluate({"role":"TE2", "routes_recent":22, "routes_previous":10,
                  "route_dropbacks_recent":40,"route_dropbacks_previous":40})
    assert b["reasons"] == ["route_velocity", "opponent_primary_suppression"]
    assert not evaluate({"n_prior_games":1,"recent_targets":3,"recent_receiving_yards":100})["flag"]


def test_target_preview_is_gated_copy_preserving_same_trial_counts():
    a = np.array([[14, 3, 6],[10,1,9]], dtype=np.int64)
    old = a.copy()
    eligible = evaluate({"role":"WR2","personnel_recent_active":True})
    b = preview_reallocation(a, player_ids=["main", "depth", "OTHER"], donor_id="main", donor_role="WR1",
                             receivers={"depth":eligible}, fraction=1., seed=7)
    np.testing.assert_array_equal(b, [[0,17,6],[0,11,9]])
    np.testing.assert_array_equal(old,a)
    z = preview_reallocation(a, player_ids=["main","depth","OTHER"], donor_id="main", donor_role="TE1",
                             receivers={"depth":eligible}, fraction=1., seed=7)
    np.testing.assert_array_equal(z,a)


def fixture(tmp, monkeypatch):
    g = "2026_13_KC_LA"
    cut = "2026-12-03T19:00:00Z"
    now = datetime(2026,12,3,19,1,tzinfo=timezone.utc)
    packet = tmp / "pregame" / "packets" / g / "packet.json"
    packet.parent.mkdir(parents=True)
    def write(p, v):
        p.write_text(json.dumps(v))
        return hashlib.sha256(p.read_bytes()).hexdigest()
    pin = write(packet, {"game":{"home":"LA","away":"KC"}})
    census = [{"team": team, "player_id": pid, "player":pid, "availability":avail,"position":"WR",
               "role_status":"verified"} for team,pid,avail in [("LA","a","available"),("KC","b","unavailable")]]
    opt = tmp / "board.json"
    bpin = write(opt, {"schema":"nfl-sunday-breakout-sidecar/1","game_id":g,"research_only":True,"projection_ready":False,
                      "forecast_changed":False, "packet_sha256":pin,"census":census,"census_verified":True,
                      "status":"RESEARCH_PARTIAL", "as_of_utc":cut,"personnel_fingerprint":"ledger"})
    legacy = {"meta":{"game":{"game_id":g,"home":"LA","away":"KC"},"engine":"sim_v7.example"},
        "unconditional_records":[{"game_id":g,"team":"LA","player_id":"a","market":"rec_yds","method":"mc",
            "scenario":"unconditional","execution_status":"OK","audit_threshold_probabilities":[
                {"threshold":80,"event":"stat_gte_threshold","probability":.25}]}]}
    def ref(name, doc):
        return {"path":name,"sha256":write(tmp/name,doc),"available_utc":cut}
    evidence = {"game_id":g,"as_of_utc":cut, "player_history":{
        "LA":{"a":{"prior_targets":2., "n_prior_games":4,"recent_targets":8,"recent_receiving_yards":70}},
        "KC":{"b":{"prior_targets":2., "n_prior_games":4,"recent_targets":8,"recent_receiving_yards":70}}},
        "opponent_reports":{}}
    bundle = tmp/"manifest.json"
    bundle_pin = write(bundle, {"schema":"nfl-breakout-radar-input/1","game_id":g,"packet_sha256":pin,
                               "as_of_utc":cut,"personnel_fingerprint":"ledger","legacy":ref("legacy.json",legacy),
                               "evidence":ref("evidence.json",evidence)})
    monkeypatch.setattr(board,"nfl_official_kickoff",lambda *_: dict(status="OK", kickoff_utc=datetime(
        2026,12,4,1,tzinfo=timezone.utc),retrieved_utc=cut,as_of=cut))
    return dict(repo=tmp, game_id=g, bundle=bundle, bundle_sha256=bundle_pin, board=opt, board_sha256=bpin, policy_now=now)


def test_board_keeps_legacy_probability_and_excludes_inactive_flag(tmp_path, monkeypatch):
    f=fixture(tmp_path,monkeypatch)
    original=(tmp_path/"legacy.json").read_bytes()
    d=board.build(**f)
    assert d["rows"][0]["legacy_mc"] == {"60+":None,"80+":.25,"100+":None}
    assert d["rows"][0]["flag"] and not d["rows"][1]["flag"]
    assert "25.0%" in board.markdown(d) and (tmp_path/"legacy.json").read_bytes()==original
    assert d["forecast_changed"] is False


def test_tamper_and_postkickoff_fail_closed(tmp_path, monkeypatch):
    f=fixture(tmp_path,monkeypatch)
    with pytest.raises(ValueError,match="pregame eligibility"):
        board.build(**(f | {"policy_now":datetime(2026,12,4,2,tzinfo=timezone.utc)}))
    (tmp_path/"evidence.json").write_text("{}")
    with pytest.raises(ValueError,match="SHA-256 mismatch"):
        board.build(**f)


def test_free_sources_exclude_current_or_future_games_and_stay_descriptive():
    import pandas as pd
    from dashboard.breakout_radar_sources import build_evidence
    rows = []
    for i, day in enumerate(("2026-11-01","2026-11-08","2026-11-15","2026-11-22","2026-12-03","2026-12-06")):
        for p,y in (("main",16),("main",5),("alt",4)):
            rows.append(dict(game_id=f"2026_{i+7:02}_KC_LA",play_id=len(rows),game_date=day,
                season_type="REG",posteam="KC",defteam="LA",receiver_player_id=p,air_yards=y,receiving_yards=y,
                pass_attempt=1,sack=0,qb_hit=0,two_point_attempt=0,complete_pass=1))
    orig=pd.DataFrame(rows)
    ids={"main":"WR","alt":"WR"}
    g="2026_13_KC_LA"
    cutoff="2026-12-03T18:00:00Z"
    a=build_evidence(g,cutoff,orig,ids)
    b=build_evidence(g,cutoff,orig.iloc[:12],ids)
    assert a==b and a["latest_pbp_game_date"]=="2026-11-22"
    leaders=a["player_history"]["KC"]
    assert leaders["main"]["role"]=="WR1" and leaders["alt"]["role"]=="WR2"
    assert leaders["alt"]["participation_status"]=="route_and_on_field_group_unknown"


def test_quote_absence_requires_complete_fresh_market_census():
    now = datetime(2026,12,3,19,tzinfo=timezone.utc)
    m = {"game_id":"2026_13_KC_LA","book":"draftkings","market":"player_reception_yds",
         "period":"FULL_GAME","observed_utc":now.isoformat(), "quotes":[
             {"player_id":"modeled","line":45.5,"over":-110,"under":-110}]}
    assert board.market_status(m,"modeled","2026_13_KC_LA",now)=="active"
    assert board.market_status(m,"absent","2026_13_KC_LA",now)=="unknown"
    assert board.market_status(m|{"complete_player_market":True},"absent","2026_13_KC_LA",now)=="verified_no_line"
    from datetime import timedelta
    assert board.market_status(m,"modeled","2026_13_KC_LA",now+timedelta(hours=7))=="unknown"
