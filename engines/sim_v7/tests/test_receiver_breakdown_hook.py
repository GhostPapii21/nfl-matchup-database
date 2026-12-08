"""The receiver/TE breakdown hook is fail-soft and observational (Rico t580u)."""
import json, sys, types
from engines.sim_v7 import cli as C

DOC = {"meta": {"game": {"game_id": "2026_13_SF_NYG"}}, "records": []}


def test_missing_hook_writes_missing_not_numbers(tmp_path, monkeypatch):
    monkeypatch.setattr(C, "RECEIVER_HOOKS", ("no_such_module_xyz",))
    md = tmp_path / "m.md"; md.write_text("")
    st = C._receiver_breakdown(DOC, str(tmp_path), str(md))
    assert st["status"] == "MISSING" and st["projection_ready"] is False
    assert "MISSING" in md.read_text()
    assert json.loads((tmp_path / "2026_13_SF_NYG.receiver_breakdown.status.json").read_text())["status"] == "MISSING"


def test_hook_called_and_markdown_appended(tmp_path, monkeypatch):
    m = types.ModuleType("fake_rb")
    m.emit = lambda doc, out: {"status": "OK", "files": ["receiver_breakdown.csv"], "rows": 2, "markdown": "## Receiver/TE breakdown\nrow"}
    monkeypatch.setitem(sys.modules, "fake_rb", m)
    monkeypatch.setattr(C, "RECEIVER_HOOKS", ("fake_rb",))
    md = tmp_path / "m.md"; md.write_text("x")
    st = C._receiver_breakdown(DOC, str(tmp_path), str(md))
    assert st["status"] == "OK" and st["rows"] == 2 and "Receiver/TE breakdown" in md.read_text()


def test_hook_exception_does_not_raise(tmp_path, monkeypatch):
    m = types.ModuleType("boom_rb")
    def emit(doc, out): raise RuntimeError("bad input")
    m.emit = emit
    monkeypatch.setitem(sys.modules, "boom_rb", m)
    monkeypatch.setattr(C, "RECEIVER_HOOKS", ("boom_rb",))
    md = tmp_path / "m.md"; md.write_text("")
    st = C._receiver_breakdown(DOC, str(tmp_path), str(md))
    assert st["status"] == "FAILED" and "bad input" in st["reason"]


def test_sim100k_receiver_breakdown_is_flagged(tmp_path, monkeypatch):
    from pipeline import phases as PH
    from pipeline import sim100k as S
    monkeypatch.setattr(S, "run", lambda g, p=None: (0, {"status": "RAN_RESEARCH_ONLY", "reasons": [], "result": {}}))
    monkeypatch.setattr(C, "RECEIVER_HOOKS", ("no_such_module_xyz",))
    monkeypatch.setattr(PH, "LEDGERS", tmp_path / "a")
    assert S.main(["--game", "2026_13_SF_NYG", "--write"]) == 0
    assert not list((tmp_path / "a").glob("*receiver_breakdown*"))
    monkeypatch.setattr(PH, "LEDGERS", tmp_path / "b")
    assert S.main(["--game", "2026_13_SF_NYG", "--write", "--receiver-breakdown"]) == 0
    st = json.loads((tmp_path / "b" / "2026_13_SF_NYG.receiver_breakdown.status.json").read_text())
    assert st["status"] == "MISSING"
