"""sim_v7 hook: receiver / TE breakdown beside every game's sim output (Rico t1231u). Observational only.

Contract (matches the research bot's draft callsite in engines/sim_v7/cli.py write() / pipeline/sim100k.py):

    emit(doc, out_dir) -> {"status": "OK"|"FAILED", "files": [...], "rows": int|None, "markdown": str}

* Never raises into the sim: every error becomes status FAILED with a reason.
* Always writes <out_dir>/<gid>.receiver_breakdown.status.json.
* Writes <out_dir>/<gid>.receiver_breakdown.{csv,json,md} on success.
* Returns the markdown; the CALLER appends it to <gid>.matchup.md (the draft callsite does this). Pass
  append_matchup=True only when calling emit() directly without that callsite, or the section is written twice.
* Reads sim draws from doc["unconditional_records"] (market rec_yds) for p10/p50/p90 when present; it never writes
  back into doc, records, gates or projection_ready. The call column is research only and must not feed slips.

All logic lives in analysis/receiver_breakdown/ (CLI: python -m analysis.receiver_breakdown --game-id ...).
"""
from __future__ import annotations

import json
import os
import traceback

HOOK_SCHEMA = "receiver-breakdown-emit/1"


def _sim_by_player(doc: dict) -> dict:
    out = {}
    for r in (doc.get("unconditional_records") or []):
        if r.get("market") != "rec_yds" or not r.get("player_id") or not r.get("distribution"):
            continue
        prev = out.get(r["player_id"])
        if prev is None or (r.get("method") == "mc" and prev.get("method") != "mc"):
            out[r["player_id"]] = r
    return out


def _cutoff(doc: dict):
    for r in (doc.get("unconditional_records") or doc.get("records") or [])[:50]:
        if r.get("source_cutoff"):
            return str(r["source_cutoff"])[:10]
    return None          # run_for_game falls back to the game's own date


def emit(doc: dict, out_dir: str, append_matchup: bool = False) -> dict:
    gid = None
    status = {"schema": HOOK_SCHEMA, "projection_ready": False, "label": "RESEARCH ONLY - NOT A PICK"}
    res = {"status": "FAILED", "files": [], "rows": None, "markdown": ""}
    try:
        gid = doc["meta"]["game"]["game_id"]
        status["game_id"] = gid
        os.makedirs(out_dir, exist_ok=True)
        from analysis.receiver_breakdown.run import run_for_game
        sim = _sim_by_player(doc)
        sim_payload = {"by_player": sim, "source": f"doc.unconditional_records rec_yds ({len(sim)} players)"} if sim else None
        fetch = os.environ.get("RECEIVER_BREAKDOWN_FETCH", "1") != "0"     # free public nflverse files only
        out = run_for_game(gid, cutoff=_cutoff(doc), out_dir=out_dir, data_dir=os.environ.get("RECEIVER_BREAKDOWN_DATA"),
                           fetch=fetch, sim=sim_payload, prefix=f"{gid}.")
        res = {"status": "OK", "files": [out["csv"], out["json"], out["md"]], "rows": out["rows"], "markdown": out["markdown"]}
        status.update(status="OK", rows=out["rows"], cutoff=out["cutoff"], files=res["files"], sim_players=len(sim))
        if append_matchup:
            with open(os.path.join(out_dir, f"{gid}.matchup.md"), "a") as f:
                f.write("\n\n" + out["markdown"])
    except (Exception, SystemExit) as ex:  # noqa: BLE001  (SystemExit from data loading included) - never raise into the sim
        res = {"status": "FAILED", "files": [], "rows": None, "markdown": "", "reason": repr(ex)}
        status.update(status="FAILED", reason=repr(ex), trace=traceback.format_exc(limit=4))
    try:
        if gid:
            with open(os.path.join(out_dir, f"{gid}.receiver_breakdown.status.json"), "w") as f:
                json.dump(status, f, indent=1, default=str)
    except Exception:  # noqa: BLE001
        pass
    return res
