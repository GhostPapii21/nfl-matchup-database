"""Engine check on the board: reads the research engines' feed (engines/board_feed.py) for a game when one exists.

The feed lives at dashboard/engine_feed/<game_id>.json and is written offline (the engines take a few minutes a game):

    python -m engines.board_feed run --games <game_id> ... --cutoff <game date> --work runs/board_feed_<date>

The board renders without it. Every feed is research only (projection_ready false).
"""
from __future__ import annotations

import json
from pathlib import Path

FEED_DIR = Path(__file__).resolve().parent / "engine_feed"
SHOW_MARKETS = ("rec_yds", "rush_yds", "targets", "receptions", "rush_att")


def load(game_id: str, feed_dir: Path | None = None) -> dict | None:
    p = (feed_dir or FEED_DIR) / f"{game_id}.json"
    if not p.exists():
        return None
    doc = json.loads(p.read_text())
    if doc.get("game_id") != game_id:
        return {"error": f"feed file names {doc.get('game_id')}, not {game_id}"}
    players = []
    for r in doc.get("players", []):
        mk = {k: v for k, v in r.get("markets", {}).items() if k in SHOW_MARKETS}
        top = max([(v.get("blend_median") or 0) for k, v in mk.items() if k in ("rec_yds", "rush_yds")] or [0])
        if top < 10 and not any((v.get("ceiling") or {}).get("flag") for v in mk.values()):
            continue   # depth players with no real projection stay off the board
        players.append({**{k: r.get(k) for k in ("player_id", "player", "team", "pos")}, "markets": mk})
    return {"built_utc": doc.get("built_utc"), "engines": doc.get("engines"), "projection_ready": False,
            "status": doc.get("status"), "ceiling_rule": doc.get("ceiling_rule"),
            "ceiling_record_2026": doc.get("ceiling_record_2026"), "ceiling_flags": doc.get("ceiling_flags", []),
            "players": players}
