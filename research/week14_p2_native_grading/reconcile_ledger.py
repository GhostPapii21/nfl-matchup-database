"""Reconcile Week 14 original-forecast grades into a COPY of the native learning ledger. Research only.

Adds an append-only "original_forecast_grades" collection. Each record has a stable id (game, record kind,
original packet git blob, market key, book, side, line), the original forecast with its pregame timestamp and
source, the actual with its source hash, the result, and evidence hashes (packet blob and sha256, grading
results file sha256, ESPN box sha256). Existing lessons/grades/recalls/diagnoses are never touched.
Re-running adds nothing; a record whose content would change raises instead of overwriting.
Never run this against the shared ledger: pass a copy with --ledger.
"""
from __future__ import annotations

import argparse, glob, hashlib, json, sys
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engines.learning_memory import load, save  # noqa: E402

KEY = "original_forecast_grades"
SCHEMA = "week14-original-forecast-grade/1"
v = lambda x: x.get("value") if isinstance(x, dict) else x


def h(obj):
    return hashlib.sha256(json.dumps(obj, sort_keys=True, default=str).encode()).hexdigest()


def fsha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def require_pregame(generated, pushed, kickoff):
    def parsed(stamp):
        if not isinstance(stamp, str):
            raise ValueError("missing original publication timestamp")
        dt = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
        if dt.utcoffset() is None:
            raise ValueError("timezone required for original publication timestamp")
        return dt
    gen, push, ko = map(parsed, (generated, pushed, kickoff))
    if not gen <= push < ko:
        raise ValueError("original forecast was not generated and published before kickoff")


def validate_merge(existing, incoming):
    have, seen, new = {}, {}, []
    already = duplicates = 0
    for row in existing:
        key = row["grade_id"]
        if key in have:
            raise ValueError("duplicate existing original forecast grade: " + key)
        have[key] = row
    for row in incoming:
        key = row["grade_id"]
        if key in seen:
            if h(seen[key]) != h(row):
                raise ValueError("conflicting duplicate incoming original forecast grade: " + key)
            duplicates += 1
            continue
        seen[key] = row
        if key in have:
            if h(have[key]) != h(row):
                raise ValueError("immutable original-forecast grade mutation: " + key)
            already += 1
        else:
            new.append(row)
    return new, duplicates, already


def blueprint_records(csv_path, proof_path):
    """Blueprint theses (data/historical/blueprint_ledger/theses/2026_wk14): all 62 were pushed to GitHub before their
    game's kickoff, so they are original pre-kickoff research forecasts of a separate engine (not the packet).
    Grades come from PR #318's research/week14_p0_acceptance/audit.py (blueprint_grades.csv)."""
    import csv
    out = []
    proofs = json.loads(Path(proof_path).read_text())
    games = {g["game_id"]: g for g in json.loads((ROOT / "research/week14_p2_native_grading/supplement.json").read_text())["games"]}
    for r in csv.DictReader(open(csv_path)):
        if r["disposition"] != "graded_research_only":
            continue
        proof = proofs.get(r["thesis_sha256"])
        game = games[r["game_id"]]
        if not proof or proof.get("game_id") != r["game_id"] or not proof.get("push_after_sha") or not proof.get("git_blob"):
            raise ValueError("missing thesis publication proof: " + r["thesis_sha256"])
        require_pregame(r["forecast_at"], proof["push_utc"], game["kickoff_utc"])
        f, y = float(r["forecast"]), float(r["actual"])
        content = {"forecast": f, "actual": y}
        out.append({"grade_id": h({"schema": SCHEMA, "blueprint_forecast_id": r["forecast_id"]}), "game_id": r["game_id"],
                    "kind": "blueprint_thesis", "market_key": f"{r['metric']}|{r['player_id']}", "market_type": r["metric"],
                    "team": r["team"], "player": r["player_id"], "source_class": "original_pre_kickoff_blueprint_thesis",
                    "forecast": f, "forecast_at": r["forecast_at"], "actual": y, "result": None, "error": round(y - f, 3),
                    "content_hash": h(content), "evidence": {"thesis_sha256": r["thesis_sha256"], "publication": proof, "kickoff_utc": game["kickoff_utc"], "blueprint_forecast_id": r["forecast_id"],
                                                             "grader": "PR #318 research/week14_p0_acceptance/audit.py"},
                    "projection_ready": False, "production_weight": 0.0, "validated": False})
    return out


def records():
    sup = json.loads((ROOT / "research/week14_p2_native_grading/supplement.json").read_text())
    games = {g["game_id"]: g for g in sup["games"]}
    provenance = json.loads((ROOT / "research/week14_p2_native_grading/publication_proof.json").read_text())
    proofs = {p["path"]: p for p in provenance["snapshots"]}
    if len(games) != len(sup["games"]):
        raise ValueError("duplicate game in packet provenance manifest")
    for game in games.values():
        require_pregame(game["packet_generated_utc"], game["push_utc"], game["kickoff_utc"])
    out = []
    input_hashes = {}

    def rec(gid, source_class, kind, market_key, forecast, forecast_at, forecast_source, actual, result, extra, results_file):
        g = games[gid]
        ident = {"schema": SCHEMA, "game_id": gid, "kind": kind, "market_key": market_key, "packet_git_blob": g["packet_git_blob"],
                 **{k: extra.get(k) for k in ("book", "side", "line")}}
        content = {"forecast": forecast, "actual": actual, "result": result}
        if results_file and results_file not in input_hashes:
            input_hashes[results_file] = fsha(ROOT / results_file)
        out.append({"grade_id": h(ident), "game_id": gid, "kind": kind, "market_key": market_key, "source_class": source_class,
                    "forecast": forecast, "forecast_at": forecast_at, "forecast_source": forecast_source,
                    "kickoff_utc": g["kickoff_utc"], "actual": actual, "result": result, **extra,
                    "content_hash": h(content),
                    "evidence": {"packet_commit": g["packet_commit"], "packet_push_utc": g["push_utc"], "packet_git_blob": g["packet_git_blob"],
                                 "packet_sha256": g["packet_sha256"], "espn_box_sha256": g["espn_box_sha256"],
                                 "results_file": results_file, "results_file_sha256": input_hashes.get(results_file)},
                    "projection_ready": False, "production_weight": 0.0, "validated": False})

    for f in sorted(glob.glob(str(ROOT / "grading/results/2026_14_*.jsonl"))):
        rel = str(Path(f).relative_to(ROOT))
        research = f.endswith(".research.jsonl")
        for line in open(f):
            r = json.loads(line)
            gid = r["game_id"]
            if research:
                path = (r.get("artifact") or {}).get("path") or ""
                snapshot = proofs.get(path)
                forecast_at = None
                if r["kind"] == "official_100k":   # the gated official ledger: a marker row, no forecast value
                    cls = "official_100k_sim_executed" if gid == "2026_14_MIN_NE" else "official_100k_sim_failed_execution"
                elif gid == "2026_14_MIN_NE":
                    cls = "locked_snapshot_of_executed_official_sim"
                else:
                    cls = "locked_snapshot_100k_sim_pregame_ungated"
                proj = r.get("projection") or r.get("probability") or {}
                if r["kind"] != "official_100k":
                    if snapshot is None or snapshot["game"] != gid or not snapshot.get("original_blob") or snapshot["original_blob"] != snapshot.get("graded_branch_blob"):
                        raise ValueError("missing publication proof for locked snapshot: " + path)
                    forecast_at = datetime.strptime(Path(path).parent.name, "%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc).isoformat()
                    require_pregame(forecast_at, snapshot["push_utc"], games[gid]["kickoff_utc"])
                rec(gid, cls, r["kind"], f"{r.get('quantity')}|{(r.get('artifact') or {}).get('path')}", v(proj), forecast_at,
                    proj.get("source"), v(r.get("actual")) if "actual" in r else r.get("outcome"),
                    v(r.get("result")) if "result" in r else r.get("brier"),
                    {"error": r.get("error_actual_minus_projection"), "snapshot_publication": snapshot,
                     "execution_marker_only": r["kind"] == "official_100k"}, rel)
                continue
            proj = r.get("projection") or {}
            extra = {"market_type": r.get("market_type"), "player": r.get("player"), "team": r.get("team"), "book": r.get("book"),
                     "side": r.get("side"), "line": v(r.get("bet_line")), "model_prob": v(r.get("model_prob")),
                     "error": r.get("error_actual_minus_projection"), "actual_source": (r.get("actual") or {}).get("source")}
            require_pregame((r.get("packet") or {}).get("generated_utc"), games[gid]["push_utc"], games[gid]["kickoff_utc"])
            cls = "original_packet_market_lean" if r["kind"] in ("flagged_prop", "team_market") else "original_packet_engine_projection"
            rec(gid, cls, r["kind"], r["market_key"], v(proj), (r.get("packet") or {}).get("generated_utc"), proj.get("source"),
                v(r.get("actual")), v(r.get("result")), extra, rel)
    sup_rel = "research/week14_p2_native_grading/supplement.json"
    for r in sup["game_script"]:
        g = games[r["game_id"]]
        rec(r["game_id"], "original_packet_engine_projection", "game_script", f"{r['metric']}|{r['team']}", r["forecast"],
            g["packet_generated_utc"], "packet team_projection.samplers.matchup_pair", r["actual"],
            r.get("hit", r.get("brier")), {"metric": r["metric"], "team": r["team"]}, sup_rel)
    for r in sup["combined_derived"]:
        g = games[r["game_id"]]
        rec(r["game_id"], "original_packet_engine_projection", "combined_rush_rec_derived", f"{r['metric']}|{r['player']}", r["forecast"],
            g["packet_generated_utc"], "sum of packet player_baselines rushing and receiving weighted means", r["actual"], None,
            {"player": r["player"], "team": r["team"], "error": r["error"]}, sup_rel)
    official = provenance["min_ne_official_sim"]
    require_pregame(official["generated_utc"], official["push_utc"], games["2026_14_MIN_NE"]["kickoff_utc"])
    for r in sup["min_ne_sim_player_box"]:
        rec(r["game_id"], "official_100k_sim_executed", "sim_player_box", f"{r['metric']}|{r['player']}", r["forecast"],
            official["generated_utc"], "pipeline/ledgers/2026_14_MIN_NE.sim100k.json#result.player_box", r["actual"], r["in_p10_p90"],
            {"player": r["player"], "team": r["team"], "error": r["error"], "p10": r["p10"], "p90": r["p90"], "sim_publication": official}, sup_rel)
    for r in sup["min_ne_sim_vs_market"]:
        rec(r["game_id"], "official_100k_sim_executed", "sim_vs_market", f"{r['market']}|{r['side']}", r["p_model"],
            official["generated_utc"], "pipeline/ledgers/2026_14_MIN_NE.sim100k.json#result.summary.vs_market", r["outcome"],
            {"brier_model": r["brier_model"], "brier_book": r["brier_book"]},
            {"book": r["book"], "side": r["side"], "line": r["line"], "p_book_novig": r["p_book_novig"], "sim_publication": official}, sup_rel)
    return out


def verify_canonical_restore(ledger_path, repo, branch):
    """Require byte-identical input restored by the guarded persistence wrapper."""
    canonical = ROOT / "research/learning_memory/ledger.json"
    if Path(ledger_path).resolve() != canonical.resolve():
        raise ValueError("hosted original grades require the authoritative restored ledger")
    baseline = (ROOT / ".learning-state-restored-base").read_text().split()
    stamp = (ROOT / ".learning-state-restored-ledger").read_text().split()
    if (len(baseline) != 3 or len(stamp) != 2 or baseline[:2] != [repo, branch]
            or baseline[2] == "absent" or stamp[0] != baseline[2]
            or stamp[1] != fsha(canonical)):
        raise ValueError("hosted original grades require matching restored commit and ledger checksum")
    return baseline[2]


def append_original_forecast_grades(doc):
    """Append the exact reviewed Week 14 inventory; never include blueprints or lessons."""
    folder = ROOT / "research/week14_p2_native_grading"
    evidence = json.loads((folder / "packet_push_evidence.json").read_text())["records"]
    games = json.loads((folder / "supplement.json").read_text())["games"]
    proof = {row["game_id"]: row for row in evidence}
    if len(games) != 15 or len(proof) != 15 or len(evidence) != 15:
        raise ValueError("hosted Week 14 intake requires 15 original packet publication proofs")
    for game in games:
        p = proof[game["game_id"]]
        if (not isinstance(p["github_activity_id"], int) or p["activity_type"] != "push"
                or p["ref"] != "refs/heads/main"
                or (p["after"], p["timestamp"], p["kickoff"], p["packet_git_blob"]) !=
                (game["push_after_sha"], game["push_utc"], game["kickoff_utc"], game["packet_git_blob"])):
            raise ValueError("packet publication proof mismatch: " + game["game_id"])
        require_pregame(game["packet_generated_utc"], p["timestamp"], p["kickoff"])
    receipt = json.loads((folder / "independent_review_receipt.json").read_text())
    stored = stored_inventory_status(doc.get(KEY, []), receipt)
    if stored["verified"]:
        # The durable copy is the reviewed inventory byte for byte. It is the authority: live result files may be
        # re-graded later, and that can neither rewrite it nor stop the learning cycle.
        return {"added": 0, "already_present": receipt["new_records"], "reviewed_records_hash": stored["hash"],
                "live_source_comparison": compare_live(doc[KEY]),
                "research_only": True, "production_weight": 0.0, "projection_ready": False}
    rows = records()
    canonical_hash = h(sorted(rows, key=lambda row: row["grade_id"]))
    if len(rows) != receipt["new_records"] or canonical_hash != receipt["canonical_records_hash"]:
        raise ValueError("hosted original grades differ from independently reviewed canonical payload")
    new, duplicates, already = validate_merge(doc.get(KEY, []), rows)
    if duplicates:
        raise ValueError("unexpected duplicate in hosted original grade inventory")
    if new:
        doc[KEY] = [*doc.get(KEY, []), *new]
    return {"added": len(new), "already_present": already, "reviewed_records_hash": canonical_hash,
            "research_only": True, "production_weight": 0.0, "projection_ready": False}


def stored_inventory_status(stored, receipt):
    """Is the durable Week 14 inventory exactly the independently reviewed one?"""
    week14 = [r for r in stored if str(r.get("game_id", "")).startswith("2026_14_")]
    ids = {r.get("grade_id") for r in week14}
    digest = h(sorted(week14, key=lambda row: row["grade_id"])) if week14 else None
    return {"verified": len(week14) == len(ids) == receipt["new_records"] and digest == receipt["canonical_records_hash"],
            "hash": digest, "records": len(week14)}


def compare_live(stored):
    """Report, never apply, differences between today's result files and the stored originals."""
    try:
        live = {r["grade_id"]: r for r in records()}
    except (OSError, ValueError, KeyError) as exc:
        return {"status": "LIVE_SOURCE_UNREADABLE", "reason": f"{type(exc).__name__}: {exc}"}
    have = {r["grade_id"]: r for r in stored if str(r.get("game_id", "")).startswith("2026_14_")}
    substance = ("forecast", "forecast_at", "kickoff_utc", "actual", "result", "content_hash")
    changed = [k for k in have.keys() & live.keys() if h(have[k]) != h(live[k])]
    revised = [k for k in changed if any(have[k].get(f) != live[k].get(f) for f in substance)]
    missing = sorted(have.keys() ^ live.keys())
    status = ("LIVE_SOURCE_REVISED_NOT_APPLIED" if revised or missing else
              "PROVENANCE_ONLY_DRIFT_NOT_APPLIED" if changed else "IDENTICAL")
    return {"status": status, "provenance_only": len(changed) - len(revised), "substantive": len(revised),
            "ids_not_in_both": len(missing), "stored_rows_mutated": 0}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--receipt", required=True)
    ap.add_argument("--blueprint-csv", default=None)
    ap.add_argument("--blueprint-proof")
    a = ap.parse_args(argv)
    if bool(a.blueprint_csv) != bool(a.blueprint_proof):
        ap.error("blueprint CSV requires a per-thesis publication proof manifest")
    if Path(a.ledger).resolve() == (ROOT / "research/learning_memory/ledger.json").resolve():
        raise SystemExit("refusing to write the shared ledger; pass a copy")
    doc = load(a.ledger)
    before = {k: len(doc.get(k, [])) for k in ("lessons", "grades", "recalls", "diagnoses")}
    base_hash = h({k: doc.get(k, []) for k in before})
    incoming = records() + (blueprint_records(a.blueprint_csv, a.blueprint_proof) if a.blueprint_csv else [])
    new, dup_in_batch, already = validate_merge(doc.get(KEY, []), incoming)
    doc.setdefault(KEY, []).extend(new)
    assert {k: len(doc.get(k, [])) for k in before} == before and h({k: doc.get(k, []) for k in before}) == base_hash
    save(a.ledger, doc)
    import collections
    rows = doc[KEY]
    receipt = {"research_only": True, "projection_ready": False, "production_weight": 0.0, "learning_complete_marked": 0,
               "added": len(new), "already_present": already, "duplicates_in_batch_skipped": dup_in_batch,
               "total_records": len(rows), "unique_ids": len({r["grade_id"] for r in rows}),
               "by_source_class": dict(collections.Counter(r["source_class"] for r in rows)),
               "by_kind": dict(collections.Counter(r["kind"] for r in rows)),
               "native_collections_unchanged": before, "native_collections_hash": base_hash,
               "records_hash": h(sorted(r["grade_id"] + r["content_hash"] for r in rows)),
               "ledger_sha256_after": fsha(a.ledger)}
    Path(a.receipt).write_text(json.dumps(receipt, indent=1, sort_keys=True) + "\n")
    print(json.dumps({k: receipt[k] for k in ("added", "already_present", "duplicates_in_batch_skipped", "total_records", "unique_ids")}))


if __name__ == "__main__":
    main()
