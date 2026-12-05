from hashlib import sha256
import json

import pytest

from engines.board_feed import build
from personnel.ledger import PersonnelError
from personnel.scenario_adapter import applied_personnel_receipt

GID, CUT = "2026_13_KC_LA", "2026-12-03"
PID = "00-0038134"


@pytest.fixture
def artifacts(tmp_path):
    cfg = {"game_id": GID, "cutoff": CUT, "exclude": [], "returning": [],
           "personnel_scenario": {"ledger_fingerprint": "a"*64, "ledger_as_of": "2026-12-03T01:00:00Z",
                                  "personnel_scenario_fingerprint": "b"*64}}
    cfg["personnel_receipt"] = applied_personnel_receipt(cfg)
    sim = {"meta": {"game": cfg}, "unconditional_records": [
        {"method": "mc", "market": "rush_att", "player_id": PID, "player_name": "Walker", "team": "KC",
         "source_cutoff": CUT, "distribution": {"median": 12, "p10": 0, "p90": 22}}]}
    sim_bytes = json.dumps(sim).encode()
    sp = {"meta": {"game_id": GID, "cutoff": CUT, "personnel_receipt": cfg["personnel_receipt"],
                   "frozen_input_sha256": sha256(sim_bytes).hexdigest()}, "records": []}
    docs = [sim, sp, sp]
    dirs = [tmp_path / k for k in ("sim", "sp", "dooe")]
    for d in dirs:
        d.mkdir()
    files = [d / f"{GID}.{suffix}.json" for d, suffix in zip(dirs, ("sim_v7", "sp", "dooe"))]
    for p, doc in zip(files, docs):
        p.write_text(json.dumps(doc))
    return dirs, files, sim


def test_verified_exact_bytes_and_default_legacy(artifacts, tmp_path):
    dirs, files, sim = artifacts
    out = tmp_path / "out"
    build(GID, *dirs, out, require_personnel_binding=True)
    f = json.loads((out / f"{GID}.json").read_bytes())
    assert f["personnel_binding_complete"] and not f["projection_ready"]
    assert f["personnel_receipt"] == sim["meta"]["game"]["personnel_receipt"]
    assert f["source_artifact_sha256"]["sim_v7"] == sha256(files[0].read_bytes()).hexdigest()
    for i,p in enumerate(files):
        x = json.loads(p.read_bytes())
        meta = x["meta"]["game"] if i == 0 else x["meta"]
        meta.pop("personnel_receipt")
        meta.pop("personnel_scenario", None)
        p.write_text(json.dumps(x))
    build(GID, *dirs, out)
    assert "personnel_receipt" not in json.loads((out / f"{GID}.json").read_bytes())
    with pytest.raises(PersonnelError, match="lacks matching"):
        build(GID, *dirs, out, require_personnel_binding=True)


@pytest.mark.parametrize("change", ["sim_whitespace", "wrong_dooe_receipt", "wrong_game", "missing_downstream"])
def test_refuses_premixed_or_stale_inputs(artifacts, tmp_path, change):
    dirs, files, _ = artifacts
    if change == "sim_whitespace":
        files[0].write_bytes(files[0].read_bytes()+b"\n")
    elif change == "missing_downstream":
        files[2].unlink()
    else:
        doc = json.loads(files[2].read_bytes())
        if change == "wrong_game":
            doc["meta"]["game_id"] = "another_game"
        else:
            doc["meta"]["personnel_receipt"] = {}
        files[2].write_text(json.dumps(doc))
    with pytest.raises(PersonnelError, match="receipt does not match|missing supplied"):
        build(GID, *dirs, tmp_path / "out")
    assert not (tmp_path / "out").exists()
