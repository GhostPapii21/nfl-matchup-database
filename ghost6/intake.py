"""Research-intake ingestion (PRs #290 / #291 style files) into Ghost6 memory.

A copied JSON file is not ingestion. Ingestion here means: schema-checked, each item given a
stable identity and an availability time, every checkable number reconciled against the
official record (gamebook receiving tables / nflverse play-by-play), and stored as an
append-only ``external_lesson`` record with status ``quarantined`` and numeric weight 0. These
records are recall-only: they are surfaced to pregame runs and to GraphQL, never used as a
projection modifier, until a held-out test promotes them through the native ledger.
"""
from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from ghost6.core import ROOT, Ghost6Error, content_hash, iso, later, git_last_commit_time

TEAM = r"(ARI|ATL|BAL|BUF|CAR|CHI|CIN|CLE|DAL|DEN|DET|GB|HOU|IND|JAX|KC|LA|LAC|LV|MIA|MIN|NE|NO|NYG|NYJ|PHI|PIT|SEA|SF|TB|TEN|WAS)"
INTAKE_SCHEMA = "research_intake_not_native_ledger"
# Official gamebook tables use NFL GSIS club codes; nflverse game ids use these. Same club, two codes.
GSIS_TO_NFLVERSE = {"ARZ": "ARI", "BLT": "BAL", "CLV": "CLE", "HST": "HOU"}

# Where the two open research PRs keep their files (read from git; never copied into main).
KNOWN_INTAKES = [
    {"pr": 290, "ref": "origin/research/week14-intraday-learning-20261213",
     "path": "research/learning_memory/week14_intraday_candidates_20261213.json", "available_at": "2026-12-13T21:05:55Z"},
    {"pr": 290, "ref": "origin/research/week14-intraday-learning-20261213",
     "path": "research/learning_memory/week14_final_score_intake_20261213.json", "available_at": "2026-12-13T21:05:55Z"},
    {"pr": 291, "ref": "origin/research/week14-reinforcement-20261214",
     "path": "research/learning_memory/week14_reinforcement_20261214.json", "available_at": "2026-12-14T05:01:44Z"},
]


# Research-intake files committed to the working tree (not on a side branch). Each must carry the intake schema
# and its own ``available_at``; lessons keep their structured fields and are stored quarantined with weight 0.
LOCAL_INTAKE_DIR = ROOT / "research" / "learning_memory" / "research_intake"


def local_intake_lessons(doc: dict, *, source_ref: str) -> list[tuple]:
    """Records for one local intake file: every lesson as an ``external_lesson`` (weight 0, quarantined)."""
    available_at = doc["available_at"]
    mandatory_teams = set()
    for n in doc.get("notes") or []:
        if n.get("mandatory"):
            mandatory_teams |= set(n.get("teams") or [])
    items = []
    for les in doc.get("lessons") or []:
        teams = sorted(set(les.get("teams") or []) or set(teams_in(f"{les.get('evidence')} {les.get('mechanism')}")))
        body = {"intake_id": les.get("id"), "lesson_id": les.get("id"), "version": les.get("version", 1),
                "category": les.get("category"), "mechanism": les.get("mechanism"),
                "supporting_evidence": les.get("evidence"), "evidence_sources": les.get("evidence_sources") or [],
                "applicability": les.get("applicability"), "supporting_cases": les.get("supporting_cases") or [],
                "contradicting_cases": les.get("contradicting_cases") or [], "recall_instruction": les.get("recall"),
                "teams": teams, "scope": {"teams": teams},
                "validation_status": les.get("validation_status") or "unvalidated_recall_only",
                "activation_status": "quarantined", "numeric_weight": 0,
                "mandatory_recall": bool(mandatory_teams & set(teams)),
                "available_at": available_at, "source_ref": source_ref, "content_hash": content_hash(les)}
        items.append(("external_lesson", f"intake:{les.get('id')}:v{les.get('version', 1)}", body, available_at))
    items.append(("external_evidence", f"intake_file:{source_ref}",
                  {"source_ref": source_ref, "content_hash": content_hash(doc), "status": doc.get("status"),
                   "numeric_weight": 0, "document": doc}, available_at))
    return items


def ingest_local_intakes(store, directory: Path | None = None) -> dict:
    """Ingest committed research-intake files (schema ``research_intake_not_native_ledger`` with ``available_at``)."""
    directory = Path(directory or LOCAL_INTAKE_DIR)
    report = {"files": [], "records_created": 0, "records_known": 0}
    for f in sorted(directory.glob("*.json")):
        doc = json.loads(f.read_text())
        if doc.get("schema") != INTAKE_SCHEMA or not doc.get("available_at"):
            continue      # other intake formats (e.g. research_intake_reconciled_v1) are read by engines/matchup_recall
        try:
            ref = f.resolve().relative_to(ROOT.resolve()).as_posix()
        except ValueError:
            ref = f.name
        items = local_intake_lessons(doc, source_ref=ref)
        written = store.put_many(items)
        created = sum(w["created"] for w in written)
        report["files"].append({"path": ref, "items": len(items), "created": created})
        report["records_created"] += created
        report["records_known"] += len(items) - created
    return report


def read_git_file(ref: str, path: str) -> dict | None:
    r = subprocess.run(["git", "show", f"{ref}:{path}"], cwd=ROOT, capture_output=True, text=True, timeout=30)
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None


def teams_in(text: str) -> list[str]:
    found = set()
    for a, b in re.findall(rf"\b{TEAM}_{TEAM}\b", text or ""):
        found |= {a, b}
    for t in re.findall(rf"\b{TEAM}\b", text or ""):
        found.add(t)
    return sorted(found)


def _official_receiving():
    import pandas as pd
    p = ROOT / "data/gamebooks/2026/combined/receiving.csv"
    if not p.exists():
        return None
    r = pd.read_csv(p)
    r["team_abbr"] = r.team_abbr.replace(GSIS_TO_NFLVERSE)
    return r[(r.scope == "final") & (r.is_total.astype(str).str.lower() == "false")]


def _pbp_receiving(game_id: str, team: str):
    import pandas as pd
    s, w = game_id.split("_")[0], int(game_id.split("_")[1])
    f = ROOT / f"data/historical/pbp_log/{s}/wk{w:02d}/{game_id}.nflverse.parquet"
    if not f.exists():
        return None
    p = pd.read_parquet(f, columns=["posteam", "receiver_player_name", "receiving_yards"])
    return p[p.posteam == team].groupby("receiver_player_name").receiving_yards.sum()


def reconcile_saints_tertiary(examples) -> list[dict]:
    """Check each (opponent, player, yards) example against official records of the NO game."""
    rec = _official_receiving()
    out = []
    for label, player, yards in examples:
        team = label.split()[0]
        wk = int(label.split("W")[1]) if " W" in label else None
        row = {"example": [label, player, yards], "status": "unverified", "official_yards": None, "game_id": None, "source": None}
        if rec is not None:
            g = rec[rec.nflverse_game_id.str.contains(r"_NO_|_NO$", regex=True) & (rec.team_abbr == team)
                    & rec.player.str.contains(player)]
            if wk is not None:
                g = g[g.nflverse_game_id.str.split("_").str[1].astype(int) == wk]
            if len(g) == 1:
                row.update(official_yards=int(g.yds.iloc[0]), game_id=g.nflverse_game_id.iloc[0],
                           source="data/gamebooks/2026/combined/receiving.csv (official NFL gamebook)")
        if row["official_yards"] is None and wk is not None:
            gid = next((f.name.split(".")[0] for f in (ROOT / f"data/historical/pbp_log/2026/wk{wk:02d}").glob("*.nflverse.parquet")
                        if re.search(rf"_(NO_{team}|{team}_NO)\.", f.name)), None)
            s = _pbp_receiving(gid, team) if gid else None
            if s is not None:
                hit = s[s.index.str.contains(player)]
                if len(hit) == 1:
                    row.update(official_yards=int(hit.iloc[0]), game_id=gid, source=f"nflverse play-by-play {gid}")
        if row["official_yards"] is not None:
            row["status"] = "reconciled" if abs(row["official_yards"] - yards) <= 1 else "mismatch"
        out.append(row)
    return out


def reconcile_scores(scores: dict, *, season: int, week: int) -> list[dict]:
    """Check reported AWAY_HOME: [away, home] scores against the official schedule results."""
    from ghost6 import schedule
    out = []
    for pair, (away_pts, home_pts) in scores.items():
        gid = f"{season}_{week:02d}_{pair}"
        g = schedule.game(gid)
        row = {"game_id": gid, "reported": [away_pts, home_pts], "official": None, "status": "unverified"}
        if g and g.away_score is not None:
            row["official"] = [int(g.away_score), int(g.home_score)]
            row["status"] = "reconciled" if row["official"] == [away_pts, home_pts] else "mismatch"
        out.append(row)
    return out


def saints_lesson(doc291: dict, *, available_at: str, source_ref: str) -> dict:
    """Saints defense lesson with the corrected WR3 vs tertiary-redistribution distinction.

    The correction (PR #292 review of official role cards, 2026-12-14): 'opponent WR3 by pregame
    depth-chart role beats his average vs NO' does NOT hold (WR3s finished under their own average
    5 of 5). What held: NO squeezed opponents' top-2 WRs and target share went to TEs/RBs/other
    tertiary receivers in 3 of 5 games (W10-12); GB (W13) and CAR (W14) broke it.
    """
    s = doc291.get("saints") or {}
    recon = reconcile_saints_tertiary(s.get("tertiary_examples") or [])
    return {
        "lesson_key": "team:NO:defense:receiving_redistribution",
        "scope": {"team": "NO", "side": "defense", "applies_to_opponents_of": "NO",
                  "positions": ["TE1", "RB1", "WR3+ (by realized tertiary target rank, not pregame role)"]},
        "mechanism": ("NO defense squeezes the opponent's top-2 WRs; volume moves to TEs, RBs and tertiary "
                      "receivers. Opponent RBs produced heavily (rush + receiving)."),
        "corrected_distinction": {
            "does_not_hold": "Opponent WR3 by pregame depth-chart role over his average (WR3s under their average 5 of 5).",
            "holds_with_caveat": "Top-2 WR squeeze with share to TE/RB in 3 of 5 (W10-W12); broken W13 GB and W14 CAR.",
            "how_to_use": "Pregame: check the opponent TE1 and RB1 roles and the top-2 WR share, not the listed WR3.",
            "source": "PR #292 defense role cards (engines/defense_role_memory.py), roles from prior target share",
        },
        "supporting_evidence": {"window": s.get("window"), "rb_rush_per_game": s.get("rb_rush_per_game"),
                                "rb_rec_per_game": s.get("rb_rec_per_game"), "rb_combined_per_game": s.get("rb_combined_per_game"),
                                "rb_aggregate_status": "reported by PR #291; reconciled to official PBP by PR #292 (107.8 + 36.8 = 144.7)",
                                "tertiary_examples": recon},
        "counterexamples": [
            {"game": "2026_13_GB_NO", "what": "GB primary WRs dominated (squeeze broke)"},
            {"game": "2026_14_NO_CAR", "what": "CAR RBs took ~65% of RB receiving yards; Tremble 87 yds included a 58-yd TD"},
        ],
        "applicability": {"next_matchups": "every remaining NO game", "requires": ["pregame depth chart", "prior target share"]},
        "confidence": "low",
        "validation_status": "unvalidated_recall_only",
        "activation_status": "quarantined",
        "numeric_weight": 0,
        "mandatory_recall": True,
        "required_research": s.get("required"),
        "source_ref": source_ref,
        "available_at": available_at,
    }


RECONCILED_INTAKES = [
    "research/learning_memory/research_intake/week14_verified_game_context_20261216.json",
    "research/learning_memory/research_intake/sf_lac_receiver_redistribution_2026.json",
    "research/learning_memory/research_intake/week15_saturday_research_20261219.json",
    "research/learning_memory/research_intake/week15_saturday_graded_20261220.json",
    "research/learning_memory/research_intake/week15_team_quarter_intel_20261220.json",
    "research/learning_memory/research_intake/coverage_map_recent_games.json",
]
# Optional note fields carried into the stored record when present (lesson metadata; never weights).
OPTIONAL_NOTE_FIELDS = ("lesson_id", "observed_at", "applicable_situations", "confidence", "held_out_result",
                        "evidence_class", "contradictory_evidence", "source_evidence", "recall_eligibility")


def ingest_reconciled_intakes(store) -> dict:
    """Import reconciled research as quarantined context, never as numerical weights."""
    report = {"files": [], "records_created": 0, "records_known": 0}
    for path in RECONCILED_INTAKES:
        file = ROOT / path
        if not file.exists():
            report["files"].append({"path": path, "status": "missing"})
            continue
        doc = json.loads(file.read_text(encoding="utf-8"))
        if (doc.get("schema_version") != "research_intake_reconciled_v1"
                or doc.get("forecast_status") != "research_only"
                or doc.get("numerical_weight") != 0):
            raise Ghost6Error(f"{path}: invalid reconciled intake", code="INTAKE_INVALID")
        commit_time = git_last_commit_time(path)
        if not commit_time:
            report["files"].append({"path": path, "status": "commit_time_unavailable"})
            continue
        notes = doc.get("notes")
        if not isinstance(notes, list) or not doc.get("created_at_utc") or not doc.get("source_cutoff_utc"):
            raise Ghost6Error(f"{path}: missing provenance", code="INTAKE_INVALID")
        items, seen = [], set()
        for note in notes:
            ident = note.get("id")
            teams = note.get("teams")
            if (not isinstance(ident, str) or not re.fullmatch(r"[a-z0-9-]+", ident)
                    or ident in seen or note.get("status") != "research_only"
                    or not isinstance(teams, list) or not teams
                    or any(not isinstance(t, str) or not re.fullmatch(TEAM, t) for t in teams)
                    or not note.get("claim") or not note.get("verified_finding")
                    or not note.get("caveats") or not note.get("available_at")):
                raise Ghost6Error(f"{path}: invalid or duplicate note {ident!r}", code="INTAKE_INVALID")
            seen.add(ident)
            available = iso(later(doc["created_at_utc"], doc["source_cutoff_utc"],
                                  doc.get("updated_at_utc"), note["available_at"], commit_time))
            body = {"intake_id": ident, "source_type": "reconciled_research_intake_v1",
                    "teams": teams, "mechanism": note["claim"],
                    "supporting_evidence": note["verified_finding"], "caveats": note["caveats"],
                    "validation_status": "unvalidated_recall_only", "activation_status": "quarantined",
                    "numeric_weight": 0, "mandatory_recall": False, "source_ref": path,
                    "content_hash": content_hash(note)}
            body.update({f: note[f] for f in OPTIONAL_NOTE_FIELDS if f in note})
            key = f"intake:{ident}"
            # A shallow checkout can report a newer commit for an unchanged file.
            # Keep the first recorded availability and avoid re-ingesting identical evidence.
            existing = store.query("external_lesson", key=key)
            if any(row["body"].get("source_ref") == path
                   and row["body"].get("content_hash") == body["content_hash"] for row in existing):
                report["records_known"] += 1
                continue
            items.append(("external_lesson", key, body, available))
        written = store.put_many(items)
        created = sum(row["created"] for row in written)
        report["records_created"] += created
        report["records_known"] += len(written) - created
        report["files"].append({"path": path, "status": "ingested", "items": len(notes)})
    return report


def ingest_known_intakes(store) -> dict:
    """Ingest PR #290/#291 intake from their git branches. Idempotent."""
    report = {"files": [], "records_created": 0, "records_known": 0}
    for spec in KNOWN_INTAKES:
        doc = read_git_file(spec["ref"], spec["path"])
        entry = {**spec, "found": doc is not None}
        if doc is None:
            report["files"].append(entry)
            continue
        if "scores" in doc and doc.get("schema") is None:
            recon = reconcile_scores(doc["scores"], season=2026, week=14)
            source_ref = f"PR #{spec['pr']} {spec['ref'].removeprefix('origin/')}:{spec['path']}"
            written = store.put_many([("external_evidence", f"intake_file:{spec['path']}",
                                       {"source_ref": source_ref, "content_hash": content_hash(doc), "status": doc.get("status"),
                                        "kind": "score_recap", "reconciliation": recon, "document": doc}, spec["available_at"])])
            entry.update(items=1, created=sum(w["created"] for w in written),
                         reconciled=sum(r["status"] == "reconciled" for r in recon), of=len(recon))
            report["records_created"] += entry["created"]
            report["files"].append(entry)
            continue
        if doc.get("schema") != INTAKE_SCHEMA:
            raise Ghost6Error(f"{spec['path']}: unexpected schema {doc.get('schema')!r}", code="INTAKE_INVALID")
        source_ref = f"PR #{spec['pr']} {spec['ref'].removeprefix('origin/')}:{spec['path']}"
        items = []
        for les in doc.get("lessons") or []:
            body = {"intake_id": les.get("id"), "mechanism": les.get("mechanism"), "supporting_evidence": les.get("evidence"),
                    "recall_instruction": les.get("recall"), "teams": teams_in(f"{les.get('evidence')} {les.get('mechanism')}"),
                    "validation_status": "unvalidated_recall_only", "activation_status": "quarantined",
                    "numeric_weight": 0, "source": les.get("source"), "availability_note": les.get("availability"),
                    "source_ref": source_ref, "content_hash": content_hash(les)}
            items.append(("external_lesson", f"intake:{les.get('id')}", body, spec["available_at"]))
        if "saints" in doc:
            sl = saints_lesson(doc, available_at=spec["available_at"], source_ref=source_ref)
            items.append(("external_lesson", sl["lesson_key"], sl, spec["available_at"]))
        items.append(("external_evidence", f"intake_file:{spec['path']}",
                      {"source_ref": source_ref, "content_hash": content_hash(doc), "status": doc.get("status"),
                       "numeric_weight": doc.get("numeric_weight", 0), "document": doc}, spec["available_at"]))
        written = store.put_many(items)
        entry.update(items=len(items), created=sum(w["created"] for w in written))
        report["records_created"] += entry["created"]
        report["records_known"] += len(items) - entry["created"]
        report["files"].append(entry)
    local = ingest_local_intakes(store)
    report["files"] += local["files"]
    report["records_created"] += local["records_created"]
    report["records_known"] += local["records_known"]
    reconciled = ingest_reconciled_intakes(store)
    report["reconciled"] = reconciled
    report["records_created"] += reconciled["records_created"]
    report["records_known"] += reconciled["records_known"]
    return report


def external_lessons_for(store, teams, as_of) -> list[dict]:
    out = []
    for key in store.keys("external_lesson", as_of=as_of):
        rec = store.latest("external_lesson", key, as_of=as_of)
        if rec is None:
            continue
        if rec["body"].get("source_type") in {"reconciled_research_intake_v1", "dual_board_postgame_v1"}:
            known = store.query("external_lesson", key=key, as_of=as_of, known_by=as_of)
            if not known:
                continue
            rec = known[-1]
        b = rec["body"]
        scope_team = (b.get("scope") or {}).get("team")
        lesson_teams = set(b.get("teams") or []) | ({scope_team} if scope_team else set())
        if lesson_teams & set(teams):
            out.append(rec)
    return out


def to_iso(v):
    return iso(v)
