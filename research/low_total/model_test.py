"""Does the player model already handle low totals and rain, or does it still miss there? (H39, H43)

    python -m research.low_total.model_test with|without       (one variant a process; writes to --out)

Walk-forward, 2024 week 5 on (2024 is an extra check: less history to learn from and no 2023 snaps), three-week blocks, same learner and settings as the current champion without the book's
player lines. "with" sees the game's closing spread and total. "without" does not see the total or team points.
"""
import json, sys
import pandas as pd
from engines.intelligence import history as H, learner as M


def main(kind, out):
    x = M.frame(H.load(), M.snaps(), pd.DataFrame(columns=[*M.KEY, "line", "fair_over"]).astype({"line": float, "fair_over": float}))
    x = x[x.k < 202616]
    cfg = json.load(open("research/learning_state/brain/state.json"))["champion"]["settings"]
    cfg = cfg | {"groups": [g for g in cfg["groups"] if g != "book"]}
    if kind == "without":
        M.GROUPS["script"] = ["spread"]
    f = M.walk(x, cfg, M.blocks(x, 202405))
    f = f.merge(x[["game_id", "player_id", "market", "pos", "total", "usual", "opp"]], on=M.KEY)
    f["mean"] = f[M.QC].mean(axis=1)
    f[[*M.KEY, "season", "week", "team", "pos", "actual", "point", "mean", "q50", "q10", "q90", "total", "usual"]].to_pickle(out)
    print(kind, len(f))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
