import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tools import spatial_v4_gate as G
from tools import sunday_full_breakdown as S


KICKOFF="2026-12-22T01:15:00Z"
ASOF="2026-12-21T15:08:30Z"
GID="2026_15_NE_KC"


def write(root,name,doc):
    raw=json.dumps(doc).encode()
    (root/name).write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()


def bundle(tmp):
    board={"game":{"game_id":GID,"away":"NE","home":"KC"},"weather":{"kickoff_utc":KICKOFF},
           "board_built_utc":"2026-12-21T15:08:25Z","result":None,"sides":{}}
    raw=json.dumps(board).encode()
    artifact={"schema":"ghost6-spatial-evidence/4","game_id":GID,"kickoff_utc":KICKOFF,
              "forecast_utc":ASOF,"sources":{},"recall_source":"recall","sides":{}}
    roster={};official={}
    def source(ident, doc):
        name=ident+'.json'
        artifact["sources"][ident]={"url":"https://example.org/fixture","publisher":"Fixture",
                                    "published_at":"2026-12-21T13:00:00Z","observed_at":"2026-12-21T14:00:00Z",
                                    "window_end":"2026-12-20T20:00:00Z","sha256":write(tmp,name,doc),"path":name}
    for row,team,opp in [(1,"NE","KC"),(2,"KC","NE")]:
        q, rb, wr, te=[f"00-{row:03}{i:04}" for i in range(4)]
        active=dict(zip((q,rb,wr,te),("QB","RB","WR","TE")))
        roster[team]={"active_offense":active,"qb_id":q}
        def m(label,keys,stats,pid=None,scope=None):
            cells={k:{f:0 for f in stats} for k in keys}
            for f in stats: cells[keys[0]][f]=1
            total={f:1 for f in stats}
            official[f"{team}:{label}"]=total.copy()
            return {"cells":cells,"official_totals":total,"windows":dict.fromkeys(G.WINDOWS,{"game_ids":["2026_14_MIN_NE"],"sample_count":1}),
                    "source_ref":"pbp","official_total_source":"official","player_id":pid,"scope":scope}
        artifact["sides"][team]={
            "offense":team,"defense":opp,"qb_id":q,"active_offense":active,"roster_source":"roster",
            "defense_pass":m("defense_pass",G.ZONES,G.PASS_STATS),
            "defense_rush":m("defense_rush",G.RUSH_LANES,G.RUSH_STATS),
            "qb_map":m("qb_map",G.ZONES,G.PASS_STATS,q,"individual_qb"),
            "receivers":{p:m(f"receivers:{p}",G.ZONES,G.PASS_STATS,p) for p in [rb,wr,te]},
            "rushers":{p:m(f"rushers:{p}",G.RUSH_LANES,G.RUSH_STATS,p) for p in [q,rb]},
            "positional_allowance":dict.fromkeys(("WR","TE","RB","RB_RUSH"),
                 {"games":1,"source_ref":"pbp","carries":1,"yards":1,"explosives":0,"touchdowns":0,
                  "targets":1,"receptions":1,"air_yards":1,"yac":0}),
            "compatibility":{z:{"qb_attempts":int(z==G.ZONES[0]),"defense_attempts":int(z==G.ZONES[0]),
                                "effect_class":"descriptive"} for z in G.ZONES},
            "role_and_injury_splits":dict.fromkeys(("starter_backup","injury_return"),
                 {"source_ref":"roster","status":"unknown","detail":"testing explicit unknown"}),
            "defender_overlays":[{"name":"Test Defender","source_ref":"roster","shell":"Cover 2","player_id":f"00-{row:03}9000","evidence_class":"schematic"}],
        }
    source("pbp",{"test_only":True})
    source("official",{"game_id":GID,"official_totals_by_map":official})
    source("roster",{"game_id":GID,"teams":roster})
    from ghost6.core import content_hash
    recall={"game_id":GID,"as_of":ASOF,"kickoff":KICKOFF,"state":"READY","blockers":[],
            "silent_bypass":False,"native_lessons":[],"external_lessons":[]}
    recall["receipt_id"]=content_hash(recall)
    source("recall",recall)
    def review():
        row={"path":"artifact.json","sha256":write(tmp,"artifact.json",artifact),
             "board_sha256":hashlib.sha256(raw).hexdigest()}
        return G.audit(board,raw,(tmp,row),as_of=ASOF)
    return artifact,review


def test_positive_path(tmp_path):
    _,review=bundle(tmp_path)
    r=review()
    assert r["complete"] and r["evidence_verified"]
    assert not r["projection_ready"]


@pytest.mark.parametrize("mutation", [
    lambda d:d["sides"].pop("KC"),
    lambda d:d.update(game_id="2026_15_KC_NE"),
    lambda d:d["sides"]["NE"].pop("defense_pass"),
    lambda d:d["sides"]["NE"].pop("defense_rush"),
    lambda d:d["sides"]["NE"].pop("qb_map"),
    lambda d:d["sides"]["NE"]["receivers"].pop(next(iter(d["sides"]["NE"]["receivers"]))),
    lambda d:d["sides"]["NE"]["rushers"].clear(),
    lambda d:d["sides"]["NE"]["qb_map"].update(scope="TEAM"),
    lambda d:d["sides"]["NE"]["qb_map"]["cells"].pop("UNK"),
    lambda d:d["sides"]["NE"]["qb_map"]["cells"].pop("R0"),
    lambda d:d["sides"]["NE"]["active_offense"].update({"not-a-gsis":"WR"}),
    lambda d:d["sources"]["pbp"].update(observed_at=KICKOFF),
    lambda d:d["sources"]["roster"].update(window_end="2026-11-24T10:30:00Z",published_at="2026-11-25T10:30:00Z",observed_at="2026-11-25T10:30:00Z"),
    lambda d:d["sources"].pop("official"),
    lambda d:d["sides"]["NE"]["qb_map"]["cells"]["R1"].update(yards=float('inf')),
    lambda d:d["sides"]["NE"]["qb_map"]["cells"]["R1"].update(attempts=2),
    lambda d:d["sides"]["NE"]["qb_map"]["cells"]["R1"].update(assignment="schematic",defender_id="00-0000001"),
    lambda d:d["sides"]["NE"]["qb_map"]["cells"]["R1"].update(assignment="verified_charting",defender_id="00-0000001",charting_source="pbp"),
    lambda d:d["sides"]["NE"]["defender_overlays"][0].update(evidence_class="verified_assignment",charting_source="roster"),
    lambda d:d["sides"]["NE"]["role_and_injury_splits"].pop("starter_backup"),
    lambda d:d["sides"]["NE"]["compatibility"].clear(),
    lambda d:d["sources"].pop("recall"),
])
def test_bad_artifacts_fail_closed(tmp_path,mutation):
    d,review=bundle(tmp_path)
    mutation(d)
    assert not review()["complete"]


def test_invalid_source_bytes_not_granted(tmp_path):
    _,review=bundle(tmp_path)
    (tmp_path/"pbp.json").write_text("new bytes")
    assert not review()["complete"]


def test_cli_real_board_baseline_skip_cannot_pass(tmp_path):
    rc=S.main(["--date","2026-12-21","--baseline","skip","--out-root",str(tmp_path),"--as-of",ASOF,"--no-repo-copy"])
    assert rc==4
    doc=json.loads((tmp_path/"2026-12-21-SUNDAY"/"breakdown.json").read_text())
    assert not doc["full_breakdown_complete"]
    assert all(not g["spatial_intelligence"]["complete"] and not g["simulation_acceptance"]["accepted"] for g in doc["games"])


def test_missing_native_receipts_fail():
    assert not G.audit_native({},None,ASOF)["accepted"]


def test_direct_script_entrypoint_without_pythonpath():
    env={k:v for k,v in os.environ.items() if k!="PYTHONPATH"}
    script=Path(S.__file__).resolve()
    run=subprocess.run([sys.executable,str(script),"--date","2026-12-21","--readiness"],
                       cwd=S.REPO,env=env,text=True,capture_output=True,timeout=15)
    assert run.returncode==0, run.stderr
    doc=json.loads(run.stdout)
    assert not doc["projection_ready"] and not doc["spatial_intelligence"][GID]["complete"]
