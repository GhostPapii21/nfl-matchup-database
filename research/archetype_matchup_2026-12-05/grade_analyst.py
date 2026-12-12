"""Grade the blind AI-analyst picks (analyst/picks_*.csv) on held-out wk11-12 FanDuel lines, next to the rules and models.

    python3 research/archetype_matchup_2026-12-05/grade_analyst.py -> analyst/graded.csv, analyst_results.json
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from analyze import boot, dec  # noqa: E402
from model import grade_policy  # noqa: E402


def main():
    A = HERE / "analyst"
    picks = pd.concat([pd.read_csv(A / f) for f in ("picks_a.csv", "picks_b.csv")])
    key = pd.read_csv(A / "key.csv")
    P = pd.read_csv(HERE / "model_preds.csv")
    P = P[P.week.isin([11, 12])]
    k = key.merge(picks, left_on="rid", right_on="id")
    k["player"] = k.player_name.str.lower()
    G = P.merge(k[["game_id", "gsis", "player", "action", "confidence", "reason"]], left_on=["game_id", "gsis_id", "player"],
                right_on=["game_id", "gsis", "player"])
    assert len(G) == len(P), (len(G), len(P))
    G = G.drop_duplicates(["game_id", "gsis_id"])   # name-alias duplicate lines (Okonkwo) count once
    for c in ("rules_side", "engine_side", "p_gbm_side", "p_logit_interactions_side"):
        G[c] = G[c].fillna("")
    G["analyst_side"] = G.action.map({"OVER": "over", "ALT_OVER": "over", "UNDER": "under"}).fillna("")
    R = {"n": int(len(G)), "action_counts": G.action.value_counts().to_dict()}
    print(f"{len(G)} held-out lines; analyst actions {R['action_counts']}")
    for col, lab in [("analyst_side", "AI analyst (blind)"), ("rules_side", "tier x defense rules (in-sample design, optimistic)"),
                     ("engine_side", "PR 209 engine actions"), ("p_gbm_side", "gradient boosting"), ("p_logit_interactions_side", "interaction logistic")]:
        R[lab] = grade_policy(G, col, lab)
        f = lambda s: (f"{s['hit']:.0%} n{s['n']} ROI {s['roi']:+.0%} {s.get('roi_ci')}" if s.get("n") else "-")
        print(f"  {lab:52s} over {f(R[lab]['over'])} | under {f(R[lab]['under'])} | all {f(R[lab].get('all_bets', {}))}")
    # agreement with rules
    both = G[(G.analyst_side != "") & (G.rules_side != "")]
    R["agree_with_rules"] = {"n_both_bet": int(len(both)), "same_side": int((both.analyst_side == both.rules_side).sum())}
    print("analyst vs rules where both bet:", R["agree_with_rules"])
    agree = G[(G.analyst_side == G.rules_side) & (G.analyst_side != "")]
    R["analyst_and_rules_agree"] = grade_policy(agree, "analyst_side", "")
    print("both agree:", R["analyst_and_rules_agree"])
    # by archetype
    R["by_archetype"] = {a: grade_policy(g, "analyst_side", a) for a, g in G.groupby("archetype")}
    for a, v in R["by_archetype"].items():
        print(" ", a, v.get("all_bets"))
    G.to_csv(A / "graded.csv", index=False)
    json.dump(R, open(HERE / "analyst_results.json", "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
