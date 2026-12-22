from tools.autonomous_engine_adapters import market_audit
from engines.autonomous_learning import stamp

def test_four_books():
    def q(line,t="2026-12-06T15:00:00Z"):
        return dict(line=line,last_update=t,prices={"Over":-110,"Under":-110})
    b={"books":{"markets":{"rushing_yards|Player":{"sides":["Over","Under"],"books":{
        "fanduel":q(60.5),"draftkings":q(60.5),"pinnacle":q(61.5),"betmgm":q(60.5)}}}}}
    x=market_audit(b,stamp("2026-12-06T16:00:00Z"))
    assert len(x["groups"])==2
    assert len(x["books_seen"])==4
    b["books"]["markets"]["rushing_yards|Player"]["books"]["betmgm"]=q(60.5,"2026-12-05T15:00:00Z")
    assert len(market_audit(b,stamp("2026-12-06T16:00:00Z"))["rejected"])==1


def test_native_stage_lookup(tmp_path, monkeypatch):
    import hashlib
    import json
    from tools import autonomous_engine_adapters as adapters
    gid = "2026_15_BAL_PIT"
    rel = f"{gid}/sim_v7/{gid}.sim_v7.json"
    path = tmp_path / rel
    path.parent.mkdir(parents=True)
    raw = json.dumps({"meta": {"game": {"game_id": gid}}}).encode()
    path.write_bytes(raw)
    stage = {"status": "EXECUTED", "path": rel, "sha256": hashlib.sha256(raw).hexdigest()}
    receipt = {"game_id": gid, "schema": "nfl-week15-native-orchestration/1", "stages": {"sim_v7": stage}}
    (tmp_path / gid / "native_receipt.json").write_text(json.dumps(receipt))
    monkeypatch.setattr(adapters, "football_audit", lambda doc, source: {"path": source})
    assert adapters.audit_native(tmp_path, gid) == {"path": path}
    path.write_bytes(raw + b" ")
    assert "hash mismatch" in adapters.audit_native(tmp_path, gid)["reason"]
    assert adapters.audit_native(tmp_path, "2026_15_NO_TB")["status"] == "MISSING_SIM"
