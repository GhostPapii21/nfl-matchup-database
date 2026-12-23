"""Both permanent boards, in a real browser, offline, for several different matchups.

These prove the controls work and the boards are not tied to one game. They do not approve the look: only the owner can
do that, against fixtures/ghost6_dual_board/. No screenshot here is saved as an approved baseline.
"""
import gzip
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

import pytest

from tools import ghost6_dashboards as G
from tools.dual_board_data import build_payload
from tools.ghost6_dual_board_render import render

ROOT = Path(__file__).resolve().parents[1]
GAMES = ["2026_16_HOU_PHI", "2026_16_SF_KC", "2026_16_TB_ATL"]


def payload(gid):
    # The frozen boards of committed bundles, so a data refresh or a kickoff cannot change what is tested.
    raw = sorted((ROOT / "game_artifacts/2026/week_16" / gid / "runs").glob("*-pregame-*/evidence/board.json.gz"))[0]
    p = Path(tempfile.mkdtemp()) / f"{gid}.json"
    p.write_bytes(gzip.decompress(raw.read_bytes()))
    return build_payload(p, cutoff=json.loads(p.read_text())["board_built_utc"], repo=str(ROOT))


def drive(tmp_path, jobs):
    if not shutil.which("node"):
        pytest.skip("node is not installed")
    (tmp_path / "jobs.json").write_text(json.dumps(jobs))
    p = subprocess.run(["node", str(ROOT / "tests/browser/drive_boards.js"), str(tmp_path / "jobs.json")], capture_output=True, text=True, timeout=300)
    if p.stdout.startswith(("NO_PLAYWRIGHT", "NO_CHROMIUM")):
        if os.environ.get("GHOST6_REQUIRE_BROWSER") == "1":
            pytest.fail(p.stdout)
        pytest.skip(p.stdout.strip())
    assert p.returncode == 0, p.stderr
    return json.loads(p.stdout)


def test_registry_points_at_one_intact_implementation():
    assert G.check() == []


def test_a_changed_source_is_reported(tmp_path):
    for rel in G.files(G.load()) + [G.REGISTRY]:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / rel, tmp_path / rel)
    src = tmp_path / "tools/ghost6_dual_board_render.py"
    src.write_text(src.read_text() + "\n# drift\n")
    (tmp_path / "fixtures/ghost6_dual_board/rushing_v4_owner_reference.jpg").unlink()
    bad = G.check(tmp_path)
    assert any("hash not registered: tools/ghost6_dual_board_render.py" in b for b in bad)
    assert any("missing: fixtures/ghost6_dual_board/rushing_v4" in b for b in bad)


def test_renderer_has_no_team_built_in():
    src = (ROOT / "tools/ghost6_dual_board_render.py").read_text() + (ROOT / "tools/dual_board_data.py").read_text()
    codes = {c for f in (ROOT / "dashboard/data").glob("2026_*.json") for c in f.stem.split("_")[2:]}
    assert not [c for c in codes if re.search(rf"['\"]{c}['\"]", src)]


def test_every_control_works_offline_for_different_matchups(tmp_path):
    jobs = []
    for gid in GAMES:
        p = payload(gid)
        for b in G.load()["boards"]:
            f = tmp_path / f"{gid}_{b['renderer_kind']}.html"
            f.write_text(render(p, b["renderer_kind"]))
            jobs += [{"file": str(f), "kind": b["renderer_kind"], "width": w, "height": h} for w, h in ((375, 812), (1280, 900))]
    seen = {}
    for r in drive(tmp_path, jobs):
        where = f"{Path(r['file']).stem} at {r['width']}px"
        assert r["errors"] == [] and r["requests"] == [], where
        assert r["checks"]["overflow_px"] <= 0, where
        assert r["checks"]["sections_open"] >= 1 and r["checks"]["evidence"] >= 1, where
        away, home = Path(r["file"]).stem.split("_")[2:4]
        assert set(r["teams"]) == {away, home}, where
        panels = []
        for team, t in r["teams"].items():
            assert t["selected"] == "true", where
            for tab, v in t["tabs"].items():
                if isinstance(v, dict):
                    assert v["selected"] == "true" and v["html"] > 50, f"{where} {team} {tab}"
                    panels.append(v["markup"])
            if r["kind"] == "tactical":
                assert t["tabs"]["Zones"]["zones"] == 12, where
            else:
                assert t["tabs"]["lanes"] == 7 and t["tabs"]["heat_cells"] == 35 and t["tabs"]["runners"] >= 1, where
                assert len(set(t["tabs"]["backs"])) == t["tabs"]["runners"], "each runner must redraw the board"
        assert len(set(panels)) > len(panels) // 2, "switching team or tab must change the panel"
        seen.setdefault((r["kind"], r["width"]), []).append("".join(panels))
    assert all(len(set(v)) == len(GAMES) for v in seen.values()), "different games must show different data"


def test_defenders_without_a_slot_label_are_not_called_unknown(tmp_path):
    """The owner's V4 reference shows defenders by name only; an empty label used to print the word Unknown."""
    p = payload("2026_16_SF_KC")
    f = tmp_path / "2026_16_SF_KC_rushing.html"
    f.write_text(render(p, "rushing"))
    r = drive(tmp_path, [{"file": str(f), "kind": "rushing", "width": 390, "height": 844}])[0]
    assert "<small>Unknown</small>" not in "".join(t["tabs"]["Combined"]["markup"] for t in r["teams"].values())


def test_missing_evidence_is_shown_as_missing_not_zero(tmp_path):
    p = payload(GAMES[0])
    for team in p["teams"].values():
        team.pop("defense_zones", None)
        team.pop("spatial", None)
        for side in ("offense", "defense"):
            team[side] = {}
    f = tmp_path / "2026_16_HOU_PHI_tactical.html"
    f.write_text(render(p, "tactical"))
    g = tmp_path / "2026_16_HOU_PHI_rushing.html"
    g.write_text(render(p, "rushing"))
    tact, rush = drive(tmp_path, [{"file": str(f), "kind": "tactical", "width": 390, "height": 844}, {"file": str(g), "kind": "rushing", "width": 390, "height": 844}])
    assert tact["errors"] == [] and rush["errors"] == []
    zones = next(iter(tact["teams"].values()))["tabs"]["Zones"]["text"]
    assert zones.count("Unavailable") == 12 and "0 tgt" not in zones
