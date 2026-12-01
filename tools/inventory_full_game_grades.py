"""Audit *committed* final game grades, deduplicate by exact game_id.

Counts only game records with FINAL_GRADED, completed evidence and at least
one graded market. Historical data feeds, model simulations, live play-by-play
and *uncommitted* Render outputs are excluded; no estimates.
"""
import json
import re
import subprocess
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
GAME=re.compile(r"20\\d{2}[_-](?:REG\\d{1,2}|\\d{1,2})[_-][A-Za-z]{2,3}[_-][A-Za-z]{2,3}",re.I)
CANDIDATE=re.compile(r"grad|postgame|game_result|outcome|settled",re.I)

def main():
    files=subprocess.check_output(["git","ls-files","-z"],cwd=ROOT).decode().split("\0")
    relevant=[x for x in files if x and CANDIDATE.search(x) and x.lower().endswith((".json",".jsonl",".md",".csv"))]
    complete={}
    candidates=[]
    for rel in relevant:
        path=ROOT/rel
        if not path.is_file(): continue
        size=path.stat().st_size
        if size>7_000_000:
            candidates.append({"path":rel,"state":"UNINSPECTED_LARGE_FILE","size":size})
            continue
        try:
            if path.suffix.lower()!=".json":
                candidates.append({"path":rel,"state":"NON_JSON_UNVERIFIED"})
                continue
            d=json.loads(path.read_text())
        except (UnicodeDecodeError,ValueError,OSError):
            candidates.append({"path":rel,"state":"UNREADABLE_OR_NON_JSON"})
            continue
        if not isinstance(d,dict):continue
        gid=d.get("game_id") or (d.get("game") if isinstance(d.get("game"),str) else None)
        status=d.get("status") or d.get("grading_status")
        final=str(status).upper() in ("FINAL_GRADED","GRADE_COMPLETE","COMPLETE_FINAL","GRADED_FINAL")
        evidence=d.get("render_grade") or d.get("grading_evidence") or d.get("grade_count") or d.get("grades")
        ok=bool(gid and final and evidence and d.get("full_grade_complete",True) is not False)
        candidates.append({"path":rel,"game_id":gid,"status":status,"full":ok})
        if ok:
            complete.setdefault(gid,[]).append(rel)
    summary={"schema":"committed_final_game_grade_inventory/1",
      "definition":"Unique game_id with final grade status and explicit grading evidence in committed JSON",
      "total_tracked_files":len([p for p in files if p]),
      "candidate_files":len(relevant),
      "complete_unique_games":len(complete),
      "complete_game_ids":sorted(complete),
      "complete_game_files":complete,
      "candidate_details":candidates,
      "scope_note":"Does not include uncommitted local/Render historical backtest outputs. Non-JSON grade files are listed but cannot be certified as complete without an accepted manifest."}
    print("GRADE_REPO_INVENTORY_JSON="+json.dumps(summary,separators=(",",":"),default=str))
    if not complete:raise SystemExit(2)
if __name__=="__main__":main()
