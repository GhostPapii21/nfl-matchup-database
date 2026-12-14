"""Intelligence consumption manifest: for every research artifact, the 10 questions of Phase 5.

Consumers are found by searching the code (``git grep``) for the artifact's path or file name
outside tests and outside this package, so the manifest updates itself as wiring changes.
Columns: exists, parsed, validated, inNativeMemory, serviceAccessible, graphql, autoRecalled,
reasoningConsumer, simulationConsumer, numericValidated -> orphaned.
"""
from __future__ import annotations

import glob
import gzip
import json
import subprocess
from pathlib import Path

from ghost6.core import ROOT, content_hash

SIM_DIRS = ("engines/sim_v7", "sim/", "engines/spatial", "engines/dooe", "tools/sunday_sim", "rico_slips", "slips/")
REASONING_DIRS = ("reasoning/", "engines/", "postgame_review/", "learning/", "sunday/", "pregame/", "dashboard/")

# (id, glob or path, owner, ghost6 wiring flags, numeric_validated, note)
ARTIFACTS = [
    ("native_learning_ledger", "research/learning_memory/ledger.json", "learning loop",
     dict(native=True, service=True, graphql=True, recalled=True), False,
     "authoritative native ledger; 3 active lessons are research-probability only (production_weight_changed False)"),
    ("lessons_shadow_store", "learning/lessons_store/lessons_shadow.json", "learning loop", {}, False,
     "shadow lesson store persisted by tools/persist_learning_state.sh; separate from the native ledger (duplicate system)"),
    ("registry_fits", "learning/lessons_store/registry_fits.json", "learning loop", {}, False, None),
    ("lesson_chronology", "research/learning_memory/chronology.json", "learning loop", {}, False, None),
    ("positional_memory", "research/positional_memory_2026.json", "Codex", dict(service=False, recalled=True), False,
     "recall-only; no RB/WR/TE defensive feature passes its gate"),
    ("team_style_memory", "research/team_style_memory_2026_w1_13.json.gz", "Codex", {}, False,
     "pinned to weeks 1-13 (hashed into lesson receipts)"),
    ("blueprint_theses", "data/historical/blueprint_ledger/theses/*/*.json", "Codex", dict(service=True, graphql=True), False,
     "frozen pregame theses"),
    ("blueprint_domain_grades", "data/historical/blueprint_ledger/domain_grades.json", "Codex", {}, False, None),
    ("blueprint_mechanism_grades", "data/historical/blueprint_ledger/mechanism_grades.jsonl", "Codex", {}, False, None),
    ("pregame_boards", "dashboard/data/2026_*.json", "pregame packets", dict(service=True, graphql=True), False,
     "rebuilt in place, also after kickoff: only safe point-in-time through git history (ghost6.pit)"),
    ("edge_reliability", "reasoning/edge_reliability.json", "Codex", {}, False, "all causal edges weight 0 held-out"),
    ("sim_calibration", "sim/calibration_dev.json", "Grok", dict(service=True, graphql=True), False, None),
    ("sim_blend_weights", "sim/blend_weights.json", "Grok", dict(service=True, graphql=True), True,
     "0.2*sim+0.8*line held-out on rec yds wk10-13"),
    ("sim_heldout_backtest", "sim/backtest_heldout_wk10_13.json", "Grok", dict(service=True, graphql=True), True, None),
    ("postgame_graded_csv", "data/historical/postgame_lessons/2026_wk*_graded.csv", "postgame loop", {}, False, None),
    ("postgame_pfr_charted", "data/historical/postgame_lessons/2026_wk*_pfr.csv", "postgame loop", {}, False,
     "charted stats carried on player cards, recall only"),
    ("gamebook_grader_results", "grading/results/*.jsonl", "postgame loop", {}, False, None),
    ("official_gamebooks", "data/gamebooks/2026/combined/receiving.csv", "data", dict(service=True), True,
     "official record used for reconciliation"),
    ("pbp_log", "data/historical/pbp_log/2026/wk*/*.nflverse.parquet", "data", dict(service=True), True,
     "official record used for reconciliation (film, intake)"),
    ("slip_reads_w13", "rico_slips/data/reads_w13/*", "Grok", {}, False,
     "slip generator default --reads-dir is Week 13 (stale for later weeks); recall guard now flags it"),
    ("td_calibration", "rico_slips/data/td_calibration.json", "Grok", {}, False, None),
    ("odds_history", "data/odds_history/*", "market", {}, False, None),
    ("research_intake_pr290", "BRANCH:research/week14-intraday-learning-20261213", "research", dict(native=False, service=True, graphql=True, recalled=True), False,
     "open PR #290; ingested into Ghost6 memory as quarantined external lessons (journal), not merged files"),
    ("research_intake_pr291_saints", "BRANCH:research/week14-reinforcement-20261214", "research", dict(service=True, graphql=True, recalled=True), False,
     "open PR #291; Saints lesson ingested with corrected WR3 distinction, mandatory recall for NO games"),
    ("defense_role_cards", "BRANCH:claude/project-thread-0x0bk8:research/defense_role_cards", "PR #292", {}, False,
     "only on PR #292 branch until it merges; wired into pregame packets there"),
    ("film_intake_notes", "BRANCH:claude/project-thread-0x0bk8:research/film_intake", "PR #292", dict(service=True, graphql=True), False,
     "PR #292 file intake; Ghost6 adds a GraphQL submission path to the same quarantine rules"),
    ("week14_highlights", "BRANCH:cursor/wk14-sunday-highlights", "PR #293", {}, False, "13 official links; no consumer on main"),
]


NEEDLES = {
    "native_learning_ledger": ["learning_memory/ledger.json", "learning_memory\" / \"ledger.json"],
    "lessons_shadow_store": ["lessons_shadow.json"],
    "registry_fits": ["registry_fits.json"],
    "lesson_chronology": ["chronology.json"],
    "positional_memory": ["positional_memory_2026", "positional_memory_"],
    "team_style_memory": ["team_style_memory_2026"],
    "blueprint_theses": ["blueprint_ledger/theses", "\"theses\""],
    "blueprint_domain_grades": ["domain_grades.json"],
    "blueprint_mechanism_grades": ["mechanism_grades.jsonl"],
    "pregame_boards": ["dashboard/data", "\"dashboard\", \"data\""],
    "edge_reliability": ["edge_reliability.json"],
    "sim_calibration": ["calibration_dev.json"],
    "sim_blend_weights": ["blend_weights.json"],
    "sim_heldout_backtest": ["backtest_heldout_wk10_13"],
    "postgame_graded_csv": ["_graded.csv"],
    "postgame_pfr_charted": ["_pfr.csv"],
    "gamebook_grader_results": ["grading/results", "\"results\""],
    "official_gamebooks": ["gamebooks/2026/combined", "combined/receiving.csv"],
    "pbp_log": ["pbp_log", "nflverse.parquet"],
    "slip_reads_w13": ["reads_w13"],
    "td_calibration": ["td_calibration.json"],
    "odds_history": ["odds_history"],
}


def _grep_consumers(needle: str) -> list[str]:
    r = subprocess.run(["git", "grep", "-l", "-F", needle, "--", "*.py", "*.yml", "*.sh"], cwd=ROOT,
                       capture_output=True, text=True, timeout=60, check=False)
    return [p for p in r.stdout.splitlines() if "/tests/" not in p and not p.startswith("ghost6/")
            and not Path(p).name.startswith("test_")]


def _parse_one(path: Path):
    if path.suffix == ".json":
        return json.loads(path.read_text())
    if path.name.endswith(".json.gz"):
        return json.loads(gzip.open(path).read())
    if path.suffix == ".jsonl":
        return [json.loads(x) for x in path.read_text().splitlines()[:50] if x.strip()]
    if path.suffix == ".csv":
        return path.read_text().splitlines()[:2]
    if path.suffix == ".parquet":
        import pandas as pd
        return pd.read_parquet(path).head(1)
    return path.read_bytes()[:64]


def manifest() -> list[dict]:
    rows = []
    for aid, pattern, owner, wiring, numeric, note in ARTIFACTS:
        row = {"artifactId": aid, "path": pattern, "owner": owner, "notes": note}
        if pattern.startswith("BRANCH:"):
            row.update(exists=False, parsed=None, validated=None)
            row["notes"] = (note or "") + " [exists only on an unmerged branch]"
            consumers = []
        else:
            files = sorted(f for f in glob.glob(str(ROOT / pattern)) if Path(f).is_file())
            row["exists"] = bool(files)
            parsed = None
            if files:
                try:
                    obj = _parse_one(Path(files[-1]))
                    parsed = True
                    row["validated"] = bool(obj) if not isinstance(obj, dict) else (
                        obj.get("projection_ready") in (None, False))
                except Exception:  # noqa: BLE001 - recorded as unparsed
                    parsed = False
                    row["validated"] = False
            else:
                row["validated"] = None
            row["parsed"] = parsed
            consumers = sorted({c for n in NEEDLES.get(aid, [pattern]) for c in _grep_consumers(n)})
        row["consumers"] = consumers
        row["inNativeMemory"] = bool(wiring.get("native"))
        row["serviceAccessible"] = bool(wiring.get("service"))
        row["graphql"] = bool(wiring.get("graphql"))
        row["autoRecalled"] = bool(wiring.get("recalled"))
        row["reasoningConsumer"] = any(c.startswith(REASONING_DIRS) for c in consumers)
        row["simulationConsumer"] = any(c.startswith(SIM_DIRS) for c in consumers)
        row["numericValidated"] = bool(numeric)
        row["orphaned"] = row["exists"] is not False and not (row["reasoningConsumer"] or row["simulationConsumer"]
                                                               or row["autoRecalled"] or row["graphql"])
        rows.append(row)
    return rows


def manifest_digest(rows) -> str:
    return content_hash([{k: v for k, v in r.items() if k != "consumers"} for r in rows])
