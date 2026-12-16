"""Read-only reproduction, executed from a checkout of PR #316 exact head."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys

import pandas as pd

from engines.matchup12 import edge_layer as edge

HEAD = "908cd0aaf9596e9d640774b628b7dafd2046c785"

def main(out):
    if subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip() != HEAD:
        raise SystemExit("checkout must be pinned to exact #316")
    original = pd.read_parquet
    def exact_parquet(path, *args, **kwargs):
        if isinstance(path, (str, os.PathLike)) and not os.path.getsize(path):
            path = io.BytesIO(subprocess.check_output(
                ["git", "show", HEAD + ":" + os.path.relpath(path)]))
        return original(path, *args, **kwargs)
    pd.read_parquet = exact_parquet
    try:
        d = edge.add_components(edge._features(2026, 14), 2026)
    finally:
        pd.read_parquet = original
    st = edge.default_steps()
    names = ["champion", "champion+def_injury_boost"]
    result, predictions = edge.ablation(d, range(9, 15), steps={k: st[k] for k in names})
    x = predictions[names[1]]
    pieces = []
    for _, y in x.groupby("week"):
        y = y.sort_values("p_breakout", ascending=False).copy()
        y["rank"] = range(1, len(y) + 1)
        pieces.append(y)
    x = pd.concat(pieces)
    keys = ["game_id", "team", "player_id"]
    x["duplicate_key"] = x.duplicated(keys, keep=False)
    cols = ["week", "rank", *keys, "name", "pos", "breakout", "ppr", "rec_yds", "rush_yds",
            "p_breakout", "mean_ppr", "dib_secondary", "dib_front", "dib_lb_checkdown", "duplicate_key"]
    top = x[x["rank"] <= 10]
    assert len(top) == 60 and top.breakout.sum() == 31
    top[cols].to_csv(out / "ranked60.csv", index=False)
    top[top.breakout == 0][cols].to_csv(out / "false_positives29.csv", index=False)
    x[cols].to_csv(out / "rankings.csv.gz", index=False, compression={"method":"gzip","mtime":0})
    receipt = {"head": HEAD, "git_tree": subprocess.check_output(["git", "rev-parse", "HEAD^{tree}"], text=True).strip(),
               "python": sys.version, "pandas": pd.__version__, "input_integrity": "exact commit plus committed parquet fallback",
               "results": {name: result[name].to_dict("records") for name in names}, "rows": len(x),
               "unique_player_game_team": len(x.drop_duplicates(keys)), "distinct_top_calls": len(top.drop_duplicates(keys)),
               "point_in_time_validated": False, "untouched_holdout": False, "projection_ready": False, "production_weight": 0.0}
    (out / "receipt.json").write_text(json.dumps(receipt, indent=2) + "\n")

if __name__ == "__main__":
    main(Path(sys.argv[1]))
