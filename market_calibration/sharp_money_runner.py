"""Runner: score a slate of public/money splits with the sharp money scorer.

Usage:
    python -m market_calibration.sharp_money_runner splits.json
    python -m market_calibration.sharp_money_runner splits.json --out scoring.json

Input JSON shape (list of objects):
[
  {
    "game": "DET@ATL",
    "public_side": "DET -5.5",
    "ticket_pct_public": 90.0,
    "money_pct_public": 87.0,
    "rlm_flag": false,
    "key_number_flag": false,
    "notes": "optional"
  },
  ...
]

Prints a table and writes a JSON artifact (default: sharp_scoring.json).
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from market_calibration.sharp_money_scorer import score_slate, to_dict


def load_splits(path: str) -> list[dict]:
    data = json.loads(Path(path).read_text())
    if isinstance(data, dict) and "games" in data:
        return data["games"]
    if isinstance(data, list):
        return data
    raise ValueError("Expected a list of game dicts or an object with a 'games' key")


def print_table(results):
    print("=" * 92)
    print("SHARP vs PUBLIC SCORING")
    print("=" * 92)
    print(f"{'Game':12} {'Score':>5}  {'Sharp Side':20}  {'Recommendation':28}  Notes")
    print("-" * 92)
    for r in results:
        notes = (r.notes or "")[:40]
        print(
            f"{r.game:12} {r.confirmation_score:5}  "
            f"{r.sharp_side:20}  {r.recommendation:28}  {notes}"
        )
        print(
            f"{'':12} {'':5}  public={r.public_side} "
            f"(tickets {r.ticket_pct_public:.0f}% / money {r.money_pct_public:.0f}%)"
        )
    print()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Score public vs money splits")
    parser.add_argument("splits", help="JSON file of game splits")
    parser.add_argument("--out", default="sharp_scoring.json", help="Output JSON path")
    args = parser.parse_args(argv)

    games = load_splits(args.splits)
    results = score_slate(games)

    print_table(results)

    artifact = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "source_file": args.splits,
        "games": [to_dict(r) for r in results],
    }
    Path(args.out).write_text(json.dumps(artifact, indent=2))
    print(f"Wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
