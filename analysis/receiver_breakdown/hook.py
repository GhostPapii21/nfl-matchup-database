"""Thin hook for the sim runner: build the receiver breakdown for every game on a slate (fail-soft).

    python -m analysis.receiver_breakdown.hook --slate pregame/packets/latest.json
    python -m analysis.receiver_breakdown.hook --games 2026_13_SF_NYG,2026_13_KC_LA --out-root runs/2026-12-06

Each game is written to <out-root>/<game_id>/ (default pregame/packets/<game_id>/, next to packet.json and
brief.md). A failing game is reported and skipped; the exit code is 0 unless --strict. Data are loaded once.
"""
from __future__ import annotations

import argparse
import json
import sys
import traceback
from pathlib import Path

from . import core, data
from .run import run_for_game


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m analysis.receiver_breakdown.hook")
    ap.add_argument("--slate", help="pregame/packets/latest.json (uses its games list)")
    ap.add_argument("--games", help="comma list of game_ids")
    ap.add_argument("--out-root", help="default pregame/packets")
    ap.add_argument("--data-dir")
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--strict", action="store_true")
    a = ap.parse_args(argv)
    gids = []
    if a.slate:
        gids += [g["game_id"] for g in json.loads(Path(a.slate).read_text()).get("games", [])]
    if a.games:
        gids += [g.strip() for g in a.games.split(",") if g.strip()]
    gids = list(dict.fromkeys(gids))
    if not gids:
        print("receiver_breakdown.hook: no games", file=sys.stderr)
        return 0
    season = core.parse_game_id(gids[0])[0]
    src = data.load(season, data_dir=a.data_dir, fetch=a.fetch)
    bad = 0
    for gid in gids:
        try:
            out = str(Path(a.out_root) / gid) if a.out_root else None
            res = run_for_game(gid, out_dir=out, src=src)
            print(f"receiver_breakdown {gid}: {res['rows']} rows -> {res['md']}")
        except Exception:  # noqa: BLE001
            bad += 1
            print(f"receiver_breakdown {gid}: FAILED\n{traceback.format_exc(limit=3)}", file=sys.stderr)
    return 1 if (bad and a.strict) else 0


if __name__ == "__main__":
    raise SystemExit(main())
