import argparse
import json

from .run import run_for_game


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m analysis.receiver_breakdown",
                                 description="Per-game WR/TE breakdown (walk-forward, research only, not a pick).")
    ap.add_argument("--game-id", required=True, help="e.g. 2026_13_SF_NYG")
    ap.add_argument("--cutoff", help="YYYY-MM-DD; only games before this date are used (default: the game's date)")
    ap.add_argument("--out-dir", help="default pregame/packets/<game_id>/")
    ap.add_argument("--data-dir", help="folder with nflverse parquet/csv files (default pregame/.cache)")
    ap.add_argument("--fetch", action="store_true", help="download missing public nflverse files (free)")
    ap.add_argument("--lines-csv", help="optional FanDuel lines CSV (player,team,week,rec_yds_line,book) instead of pregame/direct_lines")
    a = ap.parse_args(argv)
    res = run_for_game(a.game_id, a.cutoff, a.out_dir, a.data_dir, a.fetch, a.lines_csv)
    res.pop("markdown", None)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
