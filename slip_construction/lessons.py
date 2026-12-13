"""slip_construction lessons for the closed learning loop (shadow / quarantined).

Own namespace and own files (slip_construction/lessons/). Never written to the projection lesson ledger,
never read by any projection engine, never touches projection weights.

Chronology: a lesson as of date D uses only slips settled strictly before D. Every lesson enters
'quarantined'. Walk-forward: for each settled date D, lessons built from dates < D are scored on date D.
Promotion is pre-registered (PROMOTION_RULE) and is never automatic: it needs Rico's explicit OK.

  python -m slip_construction.lessons                 # as of today, plus the walk-forward file
  python -m slip_construction.lessons --as-of 2026-12-07
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from . import audit
from .common import LESSONS, ROOT, UNKNOWN, dump, guard_output, now_et, rate, sha256

NAMESPACE = "slip_construction"
PROMOTION_RULE = {
    "min_walk_forward_test_slips": 30,
    "min_test_dates": 4,
    "direction_must_hold_on_share_of_dates": 0.75,
    "requires": "Rico's explicit OK; promotion only changes slip-builder rules, never projection weights",
    "auto_promote": False,
}
# Projection weight / calibration / protocol files that must be byte-identical before and after a cycle.
PROTECTED_GLOBS = [
    "engines/**/*.json", "dashboard/calibration.json", "calibration/**/*.json", "market_calibration/**/*.json",
    "research/**/weights*.json", "rico_slips/data/td_calibration.json", "evaluation/**/*.json", "**/PROTOCOL_FREEZE.json",
]


def protected_hashes(root: Path = ROOT) -> dict:
    out = {}
    for g in PROTECTED_GLOBS:
        for p in root.glob(g):
            if p.is_file():
                out[str(p.relative_to(root))] = sha256(p)
    return out


def _lid(*parts) -> str:
    return hashlib.sha256(json.dumps(parts, sort_keys=True, default=str).encode()).hexdigest()[:16]


def _settled_before(slips: list, as_of: str) -> list:
    return [s for s in slips if s.get("date") and s["date"] != UNKNOWN and s["date"] < as_of]


def build_lessons(slips: list, as_of: str) -> list:
    train = _settled_before(slips, as_of)
    if not train:
        return []
    recs = audit.classify(train)
    rep = audit.build_report(train, recs, [])
    evidence_as_of = max(s["date"] for s in train)
    base = dict(namespace=NAMESPACE, as_of=as_of, evidence_as_of=evidence_as_of, status="quarantined", shadow=True,
                applies_to="slip_builder_rules_only", projection_weights_touched=False, projection_ready=False,
                train_slips_n=len(train), promotion_rule=PROMOTION_RULE)
    out = []
    for b, r in rep["hit_rate_by_leg_count"].items():
        if r["n"]:
            out.append({**base, "key": f"leg_count_win_rate:{b}", "metric": "slip win rate", **r,
                        "claim": f"{b}-leg slips won {r['hit']} of {r['n']} settled before {as_of}."})
    lo = rep["losses"]
    for b in audit.BUCKETS:
        k = lo["multilabel_counts"][b]
        out.append({**base, "key": f"loss_bucket_share:{b}", "metric": "share of lost slips carrying the label",
                    **rate(k, lo["lost_n"]), "claim": f"{k} of {lo['lost_n']} lost slips carried {b}."})
    out.append({**base, "key": "structure_vs_projection", "metric": "structural primary among classified losses",
                **lo["structure_share"], "claim": "Share of fully-projected lost slips whose primary cause was structural."})
    for c, r in rep["leg_hit_rate_by_cushion"].items():
        out.append({**base, "key": f"cushion_hit_rate:{c}", "metric": "leg hit rate", **r,
                    "claim": f"Legs at cushion {c} hit {r['hit']} of {r['n']}."})
    for l in out:
        l["lesson_id"] = _lid(NAMESPACE, l["key"], as_of, l.get("hit"), l.get("n"))
    return out


def walk_forward(slips: list) -> dict:
    dates = sorted({s["date"] for s in slips if s.get("date") and s["date"] != UNKNOWN})
    rows = []
    for d in dates[1:]:
        lessons = {l["key"]: l for l in build_lessons(slips, d)}
        test = [s for s in slips if s.get("date") == d]
        trecs = audit.classify(test)
        trep = audit.build_report(test, trecs, [])
        for b, r in trep["hit_rate_by_leg_count"].items():
            k = f"leg_count_win_rate:{b}"
            if r["n"] and k in lessons and lessons[k]["n"]:
                rows.append({"test_date": d, "key": k, "train_rate": lessons[k]["rate"], "train_n": lessons[k]["n"],
                             "test_hit": r["hit"], "test_n": r["n"], "test_rate": r["rate"]})
    by = defaultdict(list)
    for r in rows:
        by[r["key"]].append(r)
    summary = {}
    for k, rs in by.items():
        tn = sum(r["test_n"] for r in rs)
        th = sum(r["test_hit"] for r in rs)
        summary[k] = {"test_dates": len(rs), **rate(th, tn),
                      "meets_sample_minimums": tn >= PROMOTION_RULE["min_walk_forward_test_slips"]
                      and len(rs) >= PROMOTION_RULE["min_test_dates"]}
    return {"namespace": NAMESPACE, "generated_et": now_et(), "dates": dates, "rows": rows, "summary": summary,
            "promotion_rule": PROMOTION_RULE,
            "status": "shadow; nothing promoted. Meeting sample minimums is not promotion: a directional claim must be "
                      "pre-registered and Rico must OK it."}


def build_series(slips: list, final_as_of: str | None = None) -> list:
    """Walk-forward lesson series for the learning loop (refs NFL-105): one lesson set per settled date D, each built
    only from slips settled strictly before D, plus one set as of final_as_of. The lesson store keeps every version;
    learning.lessons_loader.load_lessons(game_date, "slip_construction") then returns only versions whose evidence
    date is before the game date, and consumers take the latest per key."""
    dates = sorted({s["date"] for s in slips if s.get("date") and s["date"] != UNKNOWN})
    cuts = dates[1:] + ([final_as_of] if final_as_of and (not dates or final_as_of > dates[-1]) else [])
    out, seen = [], set()
    for d in cuts:
        for l in build_lessons(slips, d):
            assert l["evidence_as_of"] < d and l["status"] == "quarantined" and not l["projection_weights_touched"]
            if l["lesson_id"] not in seen:
                seen.add(l["lesson_id"]); out.append(l)
    return out


def run(as_of: str | None = None, out_dir: Path = LESSONS, slips=None) -> dict:
    as_of = as_of or date.today().isoformat()
    if slips is None:
        slips, _ = audit.default_slips()
    lessons = build_lessons(slips, as_of)
    wf = walk_forward(slips)
    out_dir = guard_output(Path(out_dir))
    dump(out_dir / "slip_construction_lessons.json", {"namespace": NAMESPACE, "as_of": as_of, "generated_et": now_et(),
                                                     "lessons": lessons})
    dump(out_dir / "walk_forward.json", wf)
    series = build_series(slips, as_of)
    dump(out_dir / "slip_construction_lessons_series.json", {"namespace": NAMESPACE, "as_of": as_of, "generated_et": now_et(),
                                                            "walk_forward_series": True, "lessons": series})
    return {"as_of": as_of, "lessons": len(lessons), "quarantined": sum(l["status"] == "quarantined" for l in lessons),
            "walk_forward_rows": len(wf["rows"]), "series_lessons": len(series), "out": str(out_dir)}


def cycle_step(as_of: str | None = None, runner=None, root: Path = ROOT) -> dict:
    """Optional closed-loop step. Fails loudly if any protected projection/calibration file changes."""
    before = protected_hashes(root)
    res = (runner or run)(as_of)
    after = protected_hashes(root)
    if before != after:
        changed = sorted(k for k in set(before) | set(after) if before.get(k) != after.get(k))
        raise RuntimeError("SLIP_CONSTRUCTION_WEIGHT_MUTATION: " + json.dumps(changed[:20]))
    return {"status": "RESEARCH_ONLY_QUARANTINED", "namespace": NAMESPACE, **res,
            "protected_files_checked": len(before), "protected_files_unchanged": True, "projection_ready": False}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--as-of")
    ap.add_argument("--out", default=str(LESSONS))
    a = ap.parse_args(argv)
    print(json.dumps(cycle_step(a.as_of, runner=lambda d: run(d, Path(a.out)))))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
