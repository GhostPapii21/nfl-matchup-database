import hashlib
import json

from engines.learning_memory import empty_ledger
from tools.run_learning_cycle import main


def test_real_cli_source_drift_is_nonzero_and_preserves_ledger(tmp_path, monkeypatch):
    ledger, stats, receipt = (tmp_path / p for p in ("ledger.json", "source.csv", "receipt.json"))
    ledger.write_text(json.dumps(empty_ledger() | {"source_sha256": "a" * 64}))
    stats.write_text("a different publisher revision")
    original = ledger.read_bytes()
    monkeypatch.setenv("GITHUB_SHA", "b" * 40)
    assert main(["--ledger", str(ledger), "--stats", str(stats), "--receipt", str(receipt)]) == 6
    doc = json.loads(receipt.read_bytes())
    assert doc["status"] == "SOURCE_DRIFT_NO_PROMOTION"
    assert doc["ledger_before_sha256"] == doc["ledger_after_sha256"] == hashlib.sha256(original).hexdigest()
    assert doc["projection_ready"] is False
    assert doc["revision"] == "b" * 40
    assert ledger.read_bytes() == original
