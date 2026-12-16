"""Future-known ranking diagnostics, never use as an input to the model."""
import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

SOURCE = "05b2dd8dd44b431c5c05197615cce6b03e17e6b7813e8339c8aa905200c16d07"
RANKINGS = "ddd048fb9da14588b92a24faf7f0a95c171835759443b2793c128048482bb442"
K = ["week", "game_id", "team", "player_id"]
C = ["targets_game", "carries_game", "breakout"]

def evaluate(source, rankings):
    for path, digest in ((source, SOURCE), (rankings, RANKINGS)):
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Incorrect source hash: {path}")
    p = pd.read_parquet(source, columns=K+C)
    p = p[p.week.between(9, 14)].drop_duplicates()
    if p.duplicated(K).any():
        raise ValueError("Conflicting archived outcomes")
    raw = pd.read_csv(rankings).sort_values(["week", "rank"])
    rows = raw.drop_duplicates(K).merge(p, on=K, validate="one_to_one", how="left",
                                       suffixes=("", "_source"))
    if len(raw) != 1857 or len(rows) != 1826 or rows[C[:2]].isna().any().any() or (rows.breakout != rows.breakout_source).any():
        raise ValueError("Unexpected coverage or disagreement")
    rows["total_opportunities"] = rows.targets_game + rows.carries_game
    rows["position_native_opportunities"] = rows.targets_game.where(rows.pos != "RB", rows.carries_game)
    rows["actual_combined_yards"] = rows.rec_yds + rows.rush_yds

    def true_positives(frame):
        return frame[frame.breakout.eq(1)].set_index(K)

    reports = {}
    for mode in ("targets_game", "carries_game", "total_opportunities",
                 "position_native_opportunities", "actual_combined_yards", "ppr"):
        weekly = []
        for w, frame in rows.groupby("week"):
            base = true_positives(frame.head(10))
            alt = true_positives(frame.sort_values([mode, "rank"], ascending=[False, True]).head(10))
            recovery = alt.loc[alt.index.difference(base.index)]
            loss = base.loc[base.index.difference(alt.index)]
            weekly.append({"week": int(w), "baseline_hits": len(base), "hits": len(alt),
                           "recovered": len(recovery), "lost": len(loss),
                           "hits_by_position": alt.pos.value_counts().to_dict(),
                           "recovered_by_position": recovery.pos.value_counts().to_dict(),
                           "lost_by_position": loss.pos.value_counts().to_dict()})
        reports[mode] = {"weekly": weekly, "totals": {k: sum(w[k] for w in weekly)
                         for k in ("baseline_hits", "hits", "recovered", "lost")}}
    return {"original_head": "908cd0aaf9596e9d640774b628b7dafd2046c785",
            "feature_path": "runs/matchup12/features_2026.parquet",
            "source_sha256": SOURCE, "rankings_sha256": RANKINGS, "candidate_rows": len(raw),
            "unique_keys": len(rows), "unmatched_outcome_rows": 0, "conflicting_outcome_keys": 0,
            "label_mismatches": 0, "k_per_week": 10, "production_weight": 0.0, "projection_ready": False,
            "limits": ["Future-known, descriptive oracle only; candidate pool conditioned on actual offensive snaps.",
                       "Original-score rank breaks oracle ties; no refit, heldout claim, or adaptive promotion.",
                       "PPR and realized yardage are label-adjacent ceilings, not explanatory attribution."],
            "reports": reports}

if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("features", type=Path)
    ap.add_argument("rankings", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    args.out.write_text(json.dumps(evaluate(args.features, args.rankings), indent=2, sort_keys=True) + "\n")
