"""Local launch-contract tests; these do not claim that Render executed."""
import os
from pathlib import Path
import subprocess


ROOT = Path(__file__).resolve().parents[2]
HOOK = ROOT / "tools/run_spatial_full_breakdown.sh"
ENV = {
    "GHOST6_FULL_BREAKDOWN": "1",
    "GHOST6_FULL_BREAKDOWN_DATE": "2026-12-21",
    "GHOST6_FULL_BREAKDOWN_AS_OF": "2026-12-21T15:08:30Z",
    "GHOST6_SPATIAL_INDEX": "spatial/verified.json",
    "GHOST6_SPATIAL_INDEX_SHA256": "d" * 64,
    "GHOST6_FULL_BREAKDOWN_ROSTER": "data/historical/nflverse/roster.parquet",
    "GHOST6_FULL_BREAKDOWN_OUTPUT": "out/unique-test",
}


def run(env):
    return subprocess.run(["bash", HOOK], cwd=ROOT, text=True, capture_output=True, env=env, timeout=4)


def test_unrequested_and_incomplete_do_not_invoke_python():
    off = run({"PATH": os.environ["PATH"], "GHOST6_FULL_BREAKDOWN": "0"})
    assert off.returncode == 0 and "NOT_REQUESTED" in off.stdout
    bad = run({"PATH":os.environ["PATH"],"GHOST6_FULL_BREAKDOWN":"1"})
    assert bad.returncode != 0
    wrong_sha = run({"PATH":os.environ["PATH"], **ENV, "GHOST6_SPATIAL_INDEX_SHA256":"bad"})
    assert wrong_sha.returncode == 4 and "INVALID_INDEX_DIGEST" in wrong_sha.stderr


def test_hook_passes_the_real_native_contract_and_propagates_failure(tmp_path):
    dummy = tmp_path / "timeout"
    dummy.write_text("#!/bin/sh\nprintf '%s\\n' \"$@\"\nexit 4\n")
    dummy.chmod(0o755)
    p = run({"PATH": f"{tmp_path}:{os.environ['PATH']}", **ENV})
    assert p.returncode == 4
    argv = p.stdout.splitlines()
    assert argv[:4] == ["900","python","-m","tools.sunday_full_breakdown"]
    for option, value in [("--date",ENV["GHOST6_FULL_BREAKDOWN_DATE"]),("--n","100000"),
                          ("--spatial-index-sha256","d"*64),("--roster-snapshot",ENV["GHOST6_FULL_BREAKDOWN_ROSTER"])]:
        assert argv[argv.index(option)+1] == value
    assert "--no-repo-copy" in argv
