"""Engine check on the board: reads the research engines' feed (engines/board_feed.py) for a game when one exists.

The feed lives at dashboard/engine_feed/<game_id>.json and is written offline (the engines take a few minutes a game):

    python -m engines.board_feed run --games <game_id> ... --cutoff <game date> --work runs/board_feed_<date>

The board renders without it. Every feed is research only (projection_ready false).
"""
from __future__ import annotations

import json
from pathlib import Path

from engines.board_feed import p_over_line

ROLE_CHECK = 0.25        # gap this big (or medians 20+ yards / 50% apart): the books likely know news the engines don't
EDGE_MIN = 0.08          # engine chance of the over minus the books' no-vig chance, at the books' main line
# Backtest on every stored pregame price (research/book_edge_backtest_2026-12-01/results.json):
#  - main lines, 2026 wk10-12, 28 games / 487 player-lines, walk-forward engines: books' no-vig Brier 0.250 beat the
#    engine blend's 0.270. The engines run low (said over 42% of the time; overs hit 50%).
#  - over leans (+8 to +25 pts): 29 of 50 won (58%), +11.9% flat at the best price (90% CI -6% to +30%): promising, not proven.
#  - under leans (-8 to -25): 85 of 168 (50.6%), -3.5%: a coin flip, so they are NOT shown as leans.
#  - gaps of 25+ pts: overs hit 48% where the engines said 8%: the books were right, hence "check the news".
#  - FanDuel alt-over rungs wk8-9 (29 games): engine >= break-even + 8 pts went -13% flat. No edge on alt ladders.
SHOW_UNDER_LEANS = False
BOOK_RECORD = {"games": 28, "player_lines": 487, "weeks": "2026 wk10-12", "brier_books": 0.2501, "brier_engines": 0.2698,
               "over_n": 50, "over_won": 29, "over_roi": 0.119, "over_roi_ci90": [-0.063, 0.297],
               "under_n": 168, "under_won": 85, "under_roi": -0.035,
               "alt_ladder_games": 29, "alt_ladder_roi_8pt": -0.134}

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
        slim = {k: {n: ({a: b for a, b in e.items() if a not in ("q", "ex")} if isinstance(e, dict) and n in ("sim_v7_mc", "spatial", "dooe") else e)
                    for n, e in v.items()} for k, v in mk.items()}   # quantiles stay in the feed file, not the page
        players.append({**{k: r.get(k) for k in ("player_id", "player", "team", "pos")}, "markets": slim})
    return {"game_id": game_id, "built_utc": doc.get("built_utc"), "engines": doc.get("engines"), "projection_ready": False,
            "status": doc.get("status"), "ceiling_rule": doc.get("ceiling_rule"),
            "ceiling_record_2026": doc.get("ceiling_record_2026"), "ceiling_flags": doc.get("ceiling_flags", []),
            "players": players}


def _norm(n: str | None) -> str:
    return (n or "").replace(" Jr.", "").replace(" Sr.", "").replace(" III", "").replace(" II", "").replace(".", "").strip().lower()


def attach_book_edges(engines: dict | None, sides: dict, feed_dir: Path | None = None) -> None:
    """Adds engines["book_edges"]: for every player with book lines on the board, the engines' range and chance of the
    over at the books' main line, against the books' no-vig chance, with the defense's big-play context. A gap of
    EDGE_MIN or more is called out as a stronger lean than the book (over or under)."""
    if not engines or engines.get("error"):
        return
    gid = engines.get("game_id")
    raw = json.loads(((feed_dir or FEED_DIR) / f"{gid}.json").read_text()) if gid else None
    feed = {_norm(p["player"]): p for p in (raw or {}).get("players", [])}
    out = []
    for sd in sides.values():
        opp = sd.get("opportunity") or {}
        ctx = (sd.get("watch") or {}).get("context") or {}
        for kind, mk, bmk in (("receivers", "rec_yds", "receiving_yards"), ("rushers", "rush_yds", "rushing_yards")):
            for e in opp.get(kind) or []:
                bl = (e.get("book_lines") or {}).get(bmk)
                fp = feed.get(_norm(e.get("player")))
                if not bl or not fp or bl.get("fair_line") is None or bl.get("fair_over") is None:
                    continue
                m = fp["markets"].get(mk)
                if not m:
                    continue
                po = p_over_line(m, float(bl["fair_line"]))
                if po["blend"] is None:
                    continue
                edge = round(po["blend"] - bl["fair_over"], 3)
                lean = "over" if edge >= EDGE_MIN else ("under" if SHOW_UNDER_LEANS and edge <= -EDGE_MIN else None)
                # a huge gap almost always means the books know a role or injury change the engines don't (Week 13:
                # books at 23.5 rush yds for a back the engines have at 63); shown as "check news", never as a lean
                med = m.get("blend_median")
                role_check = abs(edge) >= ROLE_CHECK or (med is not None and abs(med - float(bl["fair_line"])) > max(20.0, 0.5 * float(bl["fair_line"])))
                if role_check:
                    lean = None
                out.append({"player": e.get("player"), "team": sd.get("offense"), "vs": sd.get("defense"), "pos": fp.get("pos"),
                            "market": mk, "line": bl["fair_line"], "books": bl.get("books"), "book_median": bl.get("median"),
                            "market_over": bl["fair_over"], "engine_over": po["blend"], "by_engine": po["by_engine"],
                            "edge": edge, "lean": lean, "role_check": bool(role_check),
                            "engine_median": m.get("blend_median"), "engine_mid": [m.get("blend_p25"), m.get("blend_p75")],
                            "board_median": e.get("yards_median"),
                            "ceiling": (m.get("ceiling") or {}).get("flag"),
                            # the watch's defense ranks are pass-game ranks (1 = allows the most), so receivers only
                            "defense_explosive_rank": ctx.get("defense_explosive_rank") if mk == "rec_yds" else None,
                            "defense_g80_rank": ctx.get("defense_g80_rank") if mk == "rec_yds" else None})
    out.sort(key=lambda x: -abs(x["edge"]))
    engines["book_edges"] = out
    engines["book_edge_rule"] = {"edge_min": EDGE_MIN, "engines": "sim_v7 + spatial averaged", "record": BOOK_RECORD,
                               "unders_shown": SHOW_UNDER_LEANS}
