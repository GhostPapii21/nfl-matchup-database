"""Receiver tier scorer for pre-priced games.

Joins last-12 tier flags (volume alpha, explosive, slot/possession, complementary)
to frozen sim_v7 / spatial projections and companion .fanduel_draftkings_prices.json
files. Emits meet / under / exceed lean for each receiver.

Usage (from repo root):
    python tools/receiver_tier_scorer.py --frozen /path/to/sim_v7_slate --out runs/receiver_flags.json
"""
from __future__ import annotations

import argparse
import glob
import json
import os
from typing import Dict, List, Optional

# Simple tier thresholds derived from the research blueprint.
# These can be replaced with a real last-12 table later.
TIER_RULES = {
    "volume_alpha": {"min_tgt_share": 0.27, "min_catch_rate": 0.65},
    "explosive": {"min_adot": 12.0, "min_yards_per_tgt": 9.0},
    "slot_possession": {"min_catch_rate": 0.70, "max_adot": 10.0},
    "complementary": {},
}

# Placeholder last-12 profiles for key Sunday / recent players.
# In production this would be loaded from a parquet or the opportunity engine.
LAST12: Dict[str, Dict] = {
    "Amon-Ra St. Brown": {"tgt_share": 0.295, "catch_rate": 0.72, "adot": 9.0, "ypt": 8.8, "tier": "volume_alpha"},
    "Drake London": {"tgt_share": 0.292, "catch_rate": 0.63, "adot": 10.7, "ypt": 10.2, "tier": "volume_alpha"},
    "Malik Nabers": {"tgt_share": 0.285, "catch_rate": 0.67, "adot": 11.3, "ypt": 8.0, "tier": "volume_alpha"},
    "Chris Olave": {"tgt_share": 0.279, "catch_rate": 0.66, "adot": 13.9, "ypt": 8.8, "tier": "explosive"},
    "Ja'Marr Chase": {"tgt_share": 0.260, "catch_rate": 0.69, "adot": 10.6, "ypt": 9.1, "tier": "explosive"},
    "Matthew Golden": {"tgt_share": 0.274, "catch_rate": 0.56, "adot": 14.1, "ypt": 8.4, "tier": "explosive"},
    "Tee Higgins": {"tgt_share": 0.205, "catch_rate": 0.72, "adot": 12.8, "ypt": 11.4, "tier": "explosive"},
    "Carnell Tate": {"tgt_share": 0.21, "catch_rate": 0.65, "adot": 11.0, "ypt": 8.5, "tier": "complementary"},
}


def load_prices(sim_path: str) -> Dict:
    bp = sim_path.replace(".sim_v7.json", ".fanduel_draftkings_prices.json")
    if not os.path.exists(bp):
        return {}
    quotes = json.load(open(bp)).get("quotes", [])
    out = {}
    for q in quotes:
        if q.get("market") in ("rec_yds", "receptions") and q.get("player"):
            key = (q["player"], q["market"])
            out.setdefault(key, []).append(float(q["line"]))
    return out


def flag_receiver(name: str, proj_median: Optional[float], proj_p90: Optional[float],
                  line: Optional[float], profile: Dict) -> Dict:
    if line is None or proj_median is None:
        return {"lean": "unknown", "reason": "missing line or projection"}

    tier = profile.get("tier", "complementary")
    edge = proj_median - line
    p90_edge = (proj_p90 or proj_median) - line

    if tier == "volume_alpha" and edge > 5 and p90_edge > 15:
        lean = "exceed"
        reason = "volume alpha median and P90 both clear the line"
    elif tier == "explosive" and p90_edge > 20:
        lean = "exceed"
        reason = "explosive profile with long right tail above line"
    elif tier in ("volume_alpha", "slot_possession") and abs(edge) <= 5:
        lean = "meet"
        reason = "median near line and consistent catch-rate profile"
    elif edge < -8:
        lean = "under"
        reason = "median well below line"
    else:
        lean = "meet"
        reason = "neutral edge"

    return {
        "lean": lean,
        "reason": reason,
        "tier": tier,
        "edge_median": round(edge, 1),
        "edge_p90": round(p90_edge, 1),
    }


def score_slate(frozen_dir: str) -> List[Dict]:
    results = []
    for path in glob.glob(os.path.join(frozen_dir, "*.sim_v7.json")):
        if path.endswith("residual.json"):
            continue
        gid = os.path.basename(path).split(".")[0]
        fz = json.load(open(path))
        prices = load_prices(path)
        # Minimal projection extraction: look for player medians if present.
        # In a full integration this would read the spatial or sim_v7 summary records.
        players = []
        for tm, plist in fz.get("meta", {}).get("players", {}).items():
            for p in plist:
                if p.get("role") in ("SKILL", "QB"):
                    players.append(p.get("name") or p.get("gsis"))
        for name in players:
            profile = LAST12.get(name, {"tier": "complementary"})
            lines = prices.get((name, "rec_yds"), [])
            line = max(lines) if lines else None
            # Placeholder: real median/P90 would come from the projection records.
            # For now we emit the structure so the flags can be filled once
            # the sim summaries are joined.
            flag = flag_receiver(name, None, None, line, profile)
            results.append({
                "game_id": gid,
                "player": name,
                "line": line,
                **flag,
            })
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frozen", required=True, help="Directory containing *.sim_v7.json + prices files")
    ap.add_argument("--out", default="runs/receiver_tier_flags.json")
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    flags = score_slate(args.frozen)
    json.dump(flags, open(args.out, "w"), indent=2)
    print(f"Wrote {len(flags)} receiver flags to {args.out}")


if __name__ == "__main__":
    main()
