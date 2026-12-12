import hashlib
import json

import pytest

from engines.learning_memory import empty_ledger
from tools.verify_learning_handoff import main


def _write(path, data):
    path.write_text(json.dumps(data))
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.parametrize("failure", [None, "tamper", "state_loss", "same_host", "drift"])
def test_cli_checks_pair_and_preserves_immutable_rows(tmp_path, capsys, failure):
    gl, rl, gr, rr = [tmp_path / x for x in ("g-ledger", "r-ledger", "g-receipt", "r-receipt")]
    lesson = {"lesson_id": "id", "result": "kept"}
    old = empty_ledger() | {"lessons": [lesson]}
    new = empty_ledger() | {"lessons": [] if failure == "state_loss" else [lesson, {"lesson_id": "new"}]}
    gh, rh = _write(gl, old), _write(rl, new)
    common = dict(status="RESEARCH_ONLY", projection_ready=False, revision="f" * 40,
                  source_sha256="a" * 64, checklist={"passed": True})
    _write(gr, common | dict(executor="github_actions", ran_at="2026-12-10T11:00:00Z",
                             ledger_before_sha256="b" * 64, ledger_after_sha256=gh))
    nxt = common | dict(executor="github_actions" if failure == "same_host" else "render",
                        ran_at="2026-12-10T12:00:00Z", ledger_before_sha256=gh,
                        ledger_after_sha256=rh)
    if failure == "drift":
        nxt["source_sha256"] = "c" * 64
    _write(rr, nxt)
    if failure == "tamper":
        rl.write_text(rl.read_text() + " ")
    code = main(["--first-ledger", str(gl), "--first-receipt", str(gr), "--next-ledger", str(rl),
                 "--next-receipt", str(rr), "--revision", "f" * 40])
    assert code == (0 if failure is None else 2)
    assert json.loads(capsys.readouterr().out)["projection_ready"] is False
