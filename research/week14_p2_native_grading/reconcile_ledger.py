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


def blueprint_records(csv_path):
    """Blueprint theses (data/historical/blueprint_ledger/theses/2026_wk14): all 62 were pushed to GitHub before their
    game's kickoff, so they are original pre-kickoff research forecasts of a separate engine (not the packet).
    Grades come from PR #318's research/week14_p0_acceptance/audit.py (blueprint_grades.csv)."""
    import csv
    out = []
    for r in csv.DictReader(open(csv_path)):
        if r["disposition"] != "graded_research_only":
            continue
        f, y = float(r["forecast"]), float(r["actual"])
        content = {"forecast": f, "actual": y}
        out.append({"grade_id": h({"schema": SCHEMA, "blueprint_forecast_id": r["forecast_id"]}), "game_id": r["game_id"],
                    "kind": "blueprint_thesis", "market_key": f"{r['metric']}|{r['player_id']}", "market_type": r["metric"],
                    "team": r["team"], "player": r["player_id"], "source_class": "original_pre_kickoff_blueprint_thesis",
                    "forecast": f, "forecast_at": r["forecast_at"], "actual": y, "result": None, "error": round(y - f, 3),
                    "content_hash": h(content), "evidence": {"thesis_sha256": r["thesis_sha256"], "blueprint_forecast_id": r["forecast_id"],
                                                             "grader": "PR #318 research/week14_p0_acceptance/audit.py"},
                    "projection_ready": False, "production_weight": 0.0, "validated": False})
    return out


def records():
    sup = json.loads((ROOT / "research/week14_p2_native_grading/supplement.json").read_text())
    games = {g["game_id"]: g for g in sup["games"]}
    out = []

    def rec(gid, source_class, kind, market_key, forecast, forecast_at, forecast_source, actual, result, extra, results_file):
        g = games[gid]
        ident = {"schema": SCHEMA, "game_id": gid, "kind": kind, "market_key": market_key, "packet_git_blob": g["packet_git_blob"],
                 **{k: extra.get(k) for k in ("book", "side", "line")}}
        content = {"forecast": forecast, "actual": actual, "result": result}
        out.append({"grade_id": h(ident), "game_id": gid, "kind": kind, "market_key": market_key, "source_class": source_class,
                    "forecast": forecast, "forecast_at": forecast_at, "forecast_source": forecast_source,
                    "kickoff_utc": g["kickoff_utc"], "actual": actual, "result": result, **extra,
                    "content_hash": h(content),
                    "evidence": {"packet_commit": g["packet_commit"], "packet_push_utc": g["push_utc"], "packet_git_blob": g["packet_git_blob"],
                                 "packet_sha256": g["packet_sha256"], "espn_box_sha256": g["espn_box_sha256"],
                                 "results_file": results_file, "results_file_sha256": fsha(ROOT / results_file) if results_file else None},
                    "projection_ready": False, "production_weight": 0.0, "validated": False})

    for f in sorted(glob.glob(str(ROOT / "grading/results/2026_14_*.jsonl"))):
        rel = str(Path(f).relative_to(ROOT))
        research = f.endswith(".research.jsonl")
        for line in open(f):
            r = json.loads(line)
            gid = r["game_id"]
            if research:
                path = (r.get("artifact") or {}).get("path") or ""
                if r["kind"] == "official_100k":   # the gated official ledger: a marker row, no forecast value
                    cls = "official_100k_sim_executed" if gid == "2026_14_MIN_NE" else "official_100k_sim_failed_execution"
                elif gid == "2026_14_MIN_NE":
                    cls = "locked_snapshot_of_executed_official_sim"
                else:
                    cls = "locked_snapshot_100k_sim_pregame_ungated"
                proj = r.get("projection") or {}
                rec(gid, cls, r["kind"], f"{r.get('quantity')}|{(r.get('artifact') or {}).get('path')}", v(proj), proj.get("pulled_utc"),
                    proj.get("source"), v(r.get("actual")), v(r.get("result")), {"error": r.get("error_actual_minus_projection")}, rel)
                continue
            proj = r.get("projection") or {}
            extra = {"market_type": r.get("market_type"), "player": r.get("player"), "team": r.get("team"), "book": r.get("book"),
                     "side": r.get("side"), "line": v(r.get("bet_line")), "model_prob": v(r.get("model_prob")),
                     "error": r.get("error_actual_minus_projection"), "actual_source": (r.get("actual") or {}).get("source")}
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
    for r in sup["min_ne_sim_player_box"]:
        rec(r["game_id"], "official_100k_sim_executed", "sim_player_box", f"{r['metric']}|{r['player']}", r["forecast"],
            "2026-12-11T01:09:54Z", "pipeline/ledgers/2026_14_MIN_NE.sim100k.json#result.player_box", r["actual"], r["in_p10_p90"],
            {"player": r["player"], "team": r["team"], "error": r["error"], "p10": r["p10"], "p90": r["p90"]}, sup_rel)
    for r in sup["min_ne_sim_vs_market"]:
        rec(r["game_id"], "official_100k_sim_executed", "sim_vs_market", f"{r['market']}|{r['side']}", r["p_model"],
            "2026-12-11T01:09:54Z", "pipeline/ledgers/2026_14_MIN_NE.sim100k.json#result.summary.vs_market", r["outcome"],
            {"brier_model": r["brier_model"], "brier_book": r["brier_book"]},
            {"book": r["book"], "side": r["side"], "line": r["line"], "p_book_novig": r["p_book_novig"]}, sup_rel)
    return out


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--ledger", required=True)
    ap.add_argument("--receipt", required=True)
    ap.add_argument("--blueprint-csv", default=None)
    a = ap.parse_args(argv)
    if Path(a.ledger).resolve() == (ROOT / "research/learning_memory/ledger.json").resolve():
        raise SystemExit("refusing to write the shared ledger; pass a copy")
    doc = load(a.ledger)
    before = {k: len(doc.get(k, [])) for k in ("lessons", "grades", "recalls", "diagnoses")}
    base_hash = h({k: doc.get(k, []) for k in before})
    have = {r["grade_id"]: r for r in doc.get(KEY, [])}
    new, dup_in_batch, already = [], 0, 0
    seen = set()
    for r in records() + (blueprint_records(a.blueprint_csv) if a.blueprint_csv else []):
        if r["grade_id"] in seen:
            dup_in_batch += 1
            continue
        seen.add(r["grade_id"])
        old = have.get(r["grade_id"])
        if old is not None:
            if old["content_hash"] != r["content_hash"]:
                raise ValueError("immutable original-forecast grade mutation: " + r["grade_id"])
            already += 1
            continue
        new.append(r)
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
