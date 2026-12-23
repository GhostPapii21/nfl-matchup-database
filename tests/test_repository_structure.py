"""The repository matches its map, and the checker catches what it claims to catch."""
import copy

import pytest

from tools import ghost6_inventory as I
from tools import ghost6_structure as S


@pytest.fixture(scope="module")
def real():
    if not (I.ROOT / ".git").exists():
        pytest.skip("not a git checkout")
    return I.analyse()


def test_repository_has_no_undocumented_violations():
    bad, _ = S.check()
    assert bad == [], "\n".join(bad)


def test_every_file_has_a_category_and_known_status(real):
    for p in list(real["files"])[::97]:
        r = I.row(p, real)
        assert r["category"] and r["status"] in I.STATUSES, p


def fake(real, *extra, **reg):
    a = dict(real, files=dict(real["files"], **{x: "0" * 40 for x in extra}), registry=copy.deepcopy(real["registry"]))
    a["registry"].update(reg)
    return a


@pytest.mark.parametrize("rule,path", [("placement", "brand_new_folder/x.py"), ("placement", "docs/tool.py"), ("game_artifacts", "game_artifacts/HOU_PHI.html"),
                                       ("archive", "docs/ghost6/11_archive/old.py"), ("registry", "engines/new_engine/core.py")])
def test_misplaced_files_are_caught(real, rule, path):
    assert any(p == path or path.startswith(p) for p, _ in getattr(S, rule)(fake(real, path)))


def test_unregistered_workflow_and_wrong_schedule_are_caught(real):
    eps = copy.deepcopy(real["registry"]["entry_points"])
    gone = next(e for e in eps if e["path"].endswith("offline-tests.yml"))
    late = next(e for e in eps if e["path"].endswith("nfl-final-watch.yml"))
    eps.remove(gone)
    late["schedule"] = "0 0 1 1 *"
    found = dict(S.entry_points(fake(real, entry_points=eps)))
    assert gone["path"] in found and "schedule" in found[late["path"]]


def test_duplicate_component_is_caught(real):
    c = real["registry"]["components"]
    assert list(S.duplicate(fake(real, components=c + [c[0]])))


def test_dependencies_follow_relative_imports_modules_and_paths():
    files = {k: "" for k in ("a/__init__.py", "a/b.py", "a/c.py", "t/run.py", "d/x.json")}
    dirs = {"a", "t", "d"}
    assert I.references("a/b.py", "from . import c\nfrom .c import z", files, dirs)["files"] >= {"a/c.py"}
    assert I.references("x.sh", "python -m t.run ../d/x.json d/x.json", files, dirs)["files"] == {"t/run.py", "d/x.json"}


def test_production_start_command_reaches_the_engines(real):
    active = I.reachable(["tools/run_autonomous_research.sh"], real["edges"])
    assert {"tools/persist_learning_state.sh", "tools/ghost6_game_bundle.py", "engines/learning_memory.py", "engines/sim_v7/cli.py", "engines/spatial/slate.py"} <= active


def test_one_game_is_found_by_id(real):
    g = I.games(real["files"])["2026_16_HOU_PHI"]
    assert "dashboard/data/2026_16_HOU_PHI.json" in g["pregame"] and not set(g["pregame"]) & set(g["postgame"])


def test_an_old_count_is_reported_but_is_not_a_violation(monkeypatch, capsys):
    from tools import ghost6_structure as X
    monkeypatch.setattr(X, "check", lambda: ([], 0))
    monkeypatch.setattr(X, "stale_tables", lambda: ["docs/ghost6/x/README.md"])
    assert X.main() == 0 and "STRUCTURE_NOTE docs/ghost6/x/README.md" in capsys.readouterr().out
