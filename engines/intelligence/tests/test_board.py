"""The supplementary board shows stored stage output and nothing else."""
import json
import os
import shutil
import subprocess

import pytest

from engines.intelligence import board, contract as C
from engines.intelligence.tests.conftest import ROOT


def test_the_board_carries_the_real_stage_output(full_run):
    html = (full_run / "intelligence/decision_board.html").read_text()
    d = json.loads(html.split('id="d">', 1)[1].split("</script>", 1)[0])
    assert len(d["pages"]) == 11 and len(d["receipts"]) == len(C.DECISION_CHAIN)
    for r in C.load_receipts(full_run):
        if r.stage.value in ("opportunity", "game_script", "coaching_decisions", "production_requirements"):
            assert C.digest(d["stages"][r.stage.value]) == r.output_hash
    assert "http" not in html.split('id="d">', 1)[0]


def test_the_board_needs_every_stage(before_run):
    with pytest.raises(C.IntelligenceGateError):
        board.render(before_run)


def test_every_page_works_in_a_browser(full_run):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    p = subprocess.run(["node", str(ROOT / "tests/browser/drive_decision_board.js"), str(full_run / "intelligence/decision_board.html")], capture_output=True, text=True, timeout=180)
    if p.returncode:
        if os.environ.get("GHOST6_REQUIRE_BROWSER") == "1":
            pytest.fail(p.stderr[-800:])
        pytest.skip("no browser: " + p.stderr[-200:])
    rows = json.loads(p.stdout)
    pages, ends = [r for r in rows if "page" in r], [r for r in rows if "arrow" in r]
    assert len(pages) == 22 and all(r["chars"] > 200 and not r["bad"] and not r["wide"] and r["filtered"] is not False for r in pages), pages
    assert all(r["errors"] == [] and r["net"] == [] and "Coaching" in r["arrow"] for r in ends)
