import hashlib
from pipeline.game_trigger_contract import REQUIRED, verify, validate_probabilities

def test_contract(tmp_path):
    p = tmp_path / "result.json"
    p.write_text("{}")
    receipt = dict(game_id="g", run_id="r", status="EXECUTED",
                   artifact=p.name, sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
                   trials=100000, runtime_seconds=1)
    rows = {k: dict(receipt) for k in REQUIRED}
    assert verify("g", "r", rows, tmp_path)["receipt_contract_passed"]
    for k in REQUIRED:
        missing = dict(rows)
        del missing[k]
        assert not verify("g", "r", missing, tmp_path)["receipt_contract_passed"]
    assert not verify("g", "different", rows, tmp_path)["receipt_contract_passed"]
    rows["sp"]["trials"] = 99999
    assert not verify("g", "r", rows, tmp_path)["receipt_contract_passed"]
    rows["sp"]["trials"] = 100000
    p.write_text("changed")
    assert not verify("g", "r", rows, tmp_path)["receipt_contract_passed"]

def test_probability_mass():
    assert validate_probabilities(dict(p_over=.4,p_under=.5,p_push=.1))
    assert not validate_probabilities(dict(p_over=.8,p_under=.8,p_push=0))
    assert not validate_probabilities(dict(p_over=.5,p_under=.5))
    assert not validate_probabilities(dict(p_over=float("nan"),p_under=.5,p_push=.5))
