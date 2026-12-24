"""A real game, rebuilt from the frozen inputs of a committed full-intelligence run."""
import gzip
import json
import shutil
from pathlib import Path

import pytest

from engines.intelligence import contract as C, pipeline

ROOT = Path(__file__).resolve().parents[3]
GAME = "2026_16_HOU_PHI"


def stored():
    runs = sorted(p.parents[1] for p in (ROOT / f"game_artifacts/2026/week_16/{GAME}/runs").glob("*/intelligence/receipts.json"))
    assert runs, "a full-intelligence HOU_PHI run must be committed"
    return runs[0]


def frozen(dst, src=None):
    src = src or stored()
    for x in ("evidence", "learning_recall", "tactical_v5", "rushing_v4", "intelligence/inputs"):
        shutil.copytree(src / x, dst / x)
    return dst


def manifest(run):
    """What the bundle writes: the identity of the chain and the hash of every file."""
    m = {"game_id": GAME, "run_id": "20261224T000000Z-pregame-00000000", "created_at": C.load_receipts(run)[0].executed_at, "evidence_cutoff": C.load_receipts(run)[0].evidence_cutoff, "intelligence": pipeline.summary(run),
         "files": {p.relative_to(run).as_posix(): {"sha256": C.digest(p.read_bytes()), "bytes": p.stat().st_size} for p in run.rglob("*") if p.is_file() and p.name != "manifest.json"}}
    (run / "manifest.json").write_text(json.dumps(m))
    return run


@pytest.fixture(scope="session")
def cutoff():
    return json.loads((stored() / "manifest.json").read_text())["evidence_cutoff"]


@pytest.fixture(scope="session")
def before_run(tmp_path_factory, cutoff):
    run = frozen(tmp_path_factory.mktemp("before"))
    pipeline.before(run, GAME, "test-run", cutoff)
    return run


@pytest.fixture(scope="session")
def sims(tmp_path_factory):
    d = tmp_path_factory.mktemp("sims")
    for f in (stored() / "simulations").glob("*.gz"):
        (d / f.name[:-3]).write_bytes(gzip.decompress(f.read_bytes()))
    (d / "result.json").write_text((stored() / "simulations/summary.json").read_text())
    return d


@pytest.fixture(scope="session")
def full_run(before_run, sims, tmp_path_factory):
    run = tmp_path_factory.mktemp("full") / "run"
    shutil.copytree(before_run, run)
    pipeline.after(run, json.loads((sims / "result.json").read_text()), sims)
    return manifest(run)


@pytest.fixture
def copy(full_run, tmp_path):
    shutil.copytree(full_run, tmp_path / "run")
    return tmp_path / "run"
