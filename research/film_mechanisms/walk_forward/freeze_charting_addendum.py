#!/usr/bin/env python3
"""Freeze charting lessons' wk14+ predictions into PREREG_ADDENDUM_CHARTING_WK14.json (sha256 of canonical body). Run once, before MIN@NE 8:15 PM ET Dec 10."""
import hashlib, json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); FM = os.path.dirname(HERE)
out = os.path.join(HERE, "PREREG_ADDENDUM_CHARTING_WK14.json")
if os.path.exists(out): print("already frozen; refusing to overwrite"); sys.exit(8)
L = json.load(open(os.path.join(FM, "charting", "CHARTING_LESSONS.json")))
preds = [{"lesson_id": l["lesson_id"], "topic": l["topic"], "spec": l["prediction"]["spec"], "rule": l["prediction"]["rule"], "baseline": l["sample"], "charted_games": l["charted_games"]} for l in L["lessons"] if l["prediction"]]
body = {"name": "PREREG_ADDENDUM_CHARTING_WK14", "version": "1.0", "mode": "shadow_only", "refs": "NFL-98",
        "approved_by": "Rico, Dec 10 2026 9:28 AM ET ('chart the five full games snap by snap'; 'test those lessons walk forward from week 14')",
        "parent_prereg_body_sha256": "640064d0b46e49d1020e2b615817c0d809b331aeed774528e991d3ce72ab2852",
        "charted_games": L["charted_games"], "lessons_total": len(L["lessons"]), "lessons_insufficient": [l["lesson_id"] for l in L["lessons"] if not l["prediction"]],
        "metric_code": "walk_forward/charting_metrics.py", "metric_code_sha256": hashlib.sha256(open(os.path.join(HERE, "charting_metrics.py"), "rb").read()).hexdigest(),
        "test_window": {"season": 2026, "weeks": "14-18 REG", "first_kickoff": "Thu Dec 10 2026 8:15 PM ET (MIN@NE)"},
        "pass_rule": "topic passes at final (after wk18) if hit rate >= 0.60 and one-sided binomial p <= 0.10 vs 0.5; passing only makes lessons eligible for Rico's approval",
        "predictions": preds}
sha = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
at = subprocess.run(["date", "+%Y-%m-%d %H:%M:%S %Z"], capture_output=True, text=True).stdout.strip()
json.dump({"frozen_at_et": at, "body_sha256": sha, "body": body}, open(out, "w"), indent=1)
open(out.replace(".json", ".sha256"), "w").write(f"{sha}  body (canonical json, sort_keys, compact)\nfrozen_at_et {at}\n")
print(sha, at, len(preds))
