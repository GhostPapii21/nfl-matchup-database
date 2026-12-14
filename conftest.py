"""Root pytest configuration so `python -m pytest` from the repo root collects cleanly.

Every test module in the repo is collected except archived records that are bound to
files or paths that are not in this checkout (each is listed with its reason). Those
archives are reproduced by their own READMEs, not by the live suite.
Install the test dependencies first: pip install -r requirements-test.txt
"""

collect_ignore_glob = [
    # copies of test files under outputs/ import modules that only existed in the source session
    "outputs/*",
    # bound to /workspace/nfl-database/... raw files that were never committed
    "data/historical/research/*",
    # archived integration record bound to the original /workspace paths and file hashes
    "research/nfl_sim_integration_2026-11-06/integration/*",
    # run from its own directory by scripts/test_offline.sh (its test_readiness.py name clashes with evaluation/tests)
    "research/nfl_sim_integration_2026-11-06/source_run_gate/*",
    # reads research/receiver_volatility_2026-11-14/rows.parquet, a scratch file that was never committed
    "research/game_types_2026-11-16/test_tiers.py",
    # legacy code kept for reference only
    "unfinished_legacy/*",
]
