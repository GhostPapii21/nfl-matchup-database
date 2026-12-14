"""Film notes from an outside analyst (e.g. Rico's ChatGPT watching the official highlights).

Ghost6 cannot watch video until YOUTUBE_API_KEY / GEMINI_API_KEY are set. As a workaround another AI
(or a person) watches the highlight and drops a JSON file in research/film_intake/<season>_wkNN/.
This module treats every such note as EXTERNALLY OBSERVED, UNVERIFIED evidence and checks it:

1. Schema check (game id, analyst, video link, observations).
2. Each observation must match a real play in the official play-by-play (quarter + clock within 30 s,
   a player who touched the ball on that play, yards within 3 of the official number). Anything that
   does not match is quarantined with the reason. Nothing is trusted because it reads well.
3. The analyst answers the same comprehension exam Ghost6's own film runs get (answers come from the
   official log, which the analyst never sees). 80%+ correct and 60%+ matched = verified.

Status is EXTERNAL_ANALYST_VERIFIED / EXTERNAL_ANALYST_UNVERIFIED / EXTERNAL_ANALYST_INVALID.
It never sets visual_input_processed: that flag means Ghost6's own video model saw frames.

    python -m engines.film_intake questions --game 2026_14_NO_CAR     # exam questions to hand the analyst
    python -m engines.film_intake check --game 2026_14_NO_CAR         # verify whatever notes are on file
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from engines import film_providers as FP

ROOT = Path(__file__).resolve().parents[1]
INTAKE = ROOT / "research" / "film_intake"
REQUIRED = ("game_id", "analyst", "videos", "observations")
YARD_TOLERANCE = 3


def questions(away, home):
    """The exam questions, fixed so they can be handed out before anyone sees the answer key."""
    return [f"Who was {away}'s most targeted receiver?", f"Who was {home}'s most targeted receiver?",
            "Which player made the longest play from scrimmage?", "Which players scored touchdowns?"]


def files_for(gid):
    s, w = gid.split("_")[0], int(gid.split("_")[1])
    return sorted(f for f in (INTAKE / f"{s}_wk{w:02d}").glob(f"{gid}.*.json") if not f.name.endswith(".verified.json"))


def validate(doc, gid):
    errs = [f"missing {k}" for k in REQUIRED if not doc.get(k)]
    if doc.get("game_id") and doc["game_id"] != gid:
        errs.append(f"game_id {doc['game_id']} is not {gid}")
    for v in doc.get("videos", []):
        if not str(v.get("url", "")).startswith(("https://www.youtube.com/", "https://youtu.be/", "https://www.nfl.com/")):
            errs.append(f"video url not an official YouTube/NFL.com link: {v.get('url')}")
    an = doc.get("analyst") or {}
    if not an.get("name") or not an.get("model"):
        errs.append("analyst needs name and model (who watched it)")
    return errs


def _yards_check(matched, plays):
    ok, bad = [], []
    for o in matched:
        if o.get("yards") is None or o.get("play_id") is None or "field goal" in str(o.get("result", "")).lower():
            ok.append(o)
            continue
        row = plays[plays.play_id == o["play_id"]]
        off = float(row.yards_gained.iloc[0]) if len(row) and "yards_gained" in row else None
        if off is not None and abs(float(o["yards"]) - off) > YARD_TOLERANCE:
            bad.append({**o, "quarantine_reason": f"says {o['yards']} yds, official play {o['play_id']} gained {off:.0f}"})
        else:
            ok.append(o)
    return ok, bad


def ingest(gid, plays, files=None):
    """Verify every external note for one game. Returns the film record the loop stores."""
    _s, _w, away, home = gid.split("_")
    key = FP.comprehension_exam(plays)
    recs = []
    for f in files if files is not None else files_for(gid):
        doc = json.loads(Path(f).read_text())
        errs = validate(doc, gid)
        rec = {"file": str(Path(f).relative_to(ROOT)) if str(f).startswith(str(ROOT)) else str(f),
               "analyst": doc.get("analyst"), "videos": doc.get("videos"), "source": "external_analyst",
               "visual_input_processed_by_ghost6": False}
        if errs:
            recs.append({**rec, "status": "EXTERNAL_ANALYST_INVALID", "errors": errs})
            continue
        v = FP.verify_observations(doc["observations"], plays)
        ok, bad = _yards_check(v["matched"], plays)
        quarantined = v["quarantined"] + bad
        n = len(doc["observations"])
        rate = round(len(ok) / n, 2) if n else None
        ex = FP.grade_exam(doc.get("answers", {}), key)
        verified = ex["passed"] and (rate or 0) >= 0.6
        recs.append({**rec, "status": "EXTERNAL_ANALYST_VERIFIED" if verified else "EXTERNAL_ANALYST_UNVERIFIED",
                     "observations": n, "matched": len(ok), "quarantined": len(quarantined), "match_rate": rate,
                     "quarantine_reasons": [q["quarantine_reason"] for q in quarantined][:20],
                     "exam": {"correct": ex["correct"], "of": ex["of"], "passed": ex["passed"],
                              "wrong": [r for r in ex["rows"] if not r["correct"]]},
                     "matched_observations": ok})
    best = next((r for r in recs if r["status"] == "EXTERNAL_ANALYST_VERIFIED"), recs[0] if recs else None)
    out = {"game_id": gid, "checked_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "status": best["status"] if best else "NO_EXTERNAL_NOTES", "film_source": "external_analyst" if best else None,
           "notes": recs, "exam_questions": questions(away, home)}
    if recs:
        s, w = gid.split("_")[0], int(gid.split("_")[1])
        dest = Path(files[0]).parent if files else INTAKE / f"{s}_wk{w:02d}"
        dest.mkdir(parents=True, exist_ok=True)
        (dest / f"{gid}.verified.json").write_text(json.dumps(out, indent=1, default=str) + "\n")
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["questions", "check"])
    ap.add_argument("--game", required=True)
    a = ap.parse_args(argv)
    _s, _w, away, home = a.game.split("_")
    if a.cmd == "questions":
        print("\n".join(questions(away, home)))
        return 0
    from postgame_review.pbp_log import load_season
    p = load_season(int(_s))
    r = ingest(a.game, p[p.game_id == a.game])
    print(json.dumps({k: r[k] for k in ("game_id", "status", "film_source")} | {"notes": [{k: n.get(k) for k in ("file", "status", "match_rate", "exam", "errors")} for n in r["notes"]]}, indent=1, default=str))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
