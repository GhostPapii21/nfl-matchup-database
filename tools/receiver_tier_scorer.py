"""Receiver tier scorer for pre-priced games.

Joins last-12 tier flags (volume alpha, explosive, slot/possession, complementary)
to frozen sim_v7 / spatial projections and companion .fanduel_draftkings_prices.json
files. Emits meet / under / exceed lean for each receiver.

Now includes a light man/zone preference flag for scheme outliers (Cleveland high-man).

Usage (from repo root):
    python tools/receiver_tier_scorer.py --frozen /path/to/sim_v7_slate --out runs/receiver_flags.json
    # Optional: --spatial runs/spatial_slate_YYYY-MM-DD to prefer spatial p50/p90
"""
from __future__ import annotations

import argparse
import glob
import json
import os
from typing import Dict, List, Optional, Tuple

# Placeholder last-12 profiles for key players. Replace with real last-12 table later.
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

# Scheme outliers for Sunday slate (man rate significantly above league ~19%).
# Cleveland is the clear primary outlier.
DEFENSE_SCHEME: Dict[str, Dict] = {
    "CLE": {"man_rate": 0.54, "zone_rate": 0.45, "note": "highest man in NFL; Cover-1 heavy"},
    "DAL": {"man_rate": 0.46, "zone_rate": 0.54, "note": "elevated man"},
    "IND": {"man_rate": 0.45, "zone_rate": 0.55, "note": "elevated man"},
    "CIN": {"man_rate": 0.44, "zone_rate": 0.56, "note": "elevated man"},
}


def load_prices(sim_path: str) -> Dict[Tuple[str, str], List[float]]:
    bp = sim_path.replace(".sim_v7.json", ".fanduel_draftkings_prices.json")
    if not os.path.exists(bp):
        return {}
    quotes = json.load(open(bp)).get("quotes", [])
    out: Dict[Tuple[str, str], List[float]] = {}
    for q in quotes:
        if q.get("market") in ("rec_yds", "receptions") and q.get("player"):
            key = (q["player"], q["market"])
            out.setdefault(key, []).append(float(q["line"]))
    return out


def load_spatial_projections(spatial_dir: Optional[str], gid: str) -> Dict[str, Dict]:
    """Return {player_name: {median, p90}} from spatial impact or records if available."""
    if not spatial_dir:
        return {}
    impact_path = os.path.join(spatial_dir, f"{gid}.sp_impact.json")
    if os.path.exists(impact_path):
        rows = json.load(open(impact_path))
        out = {}
        for r in rows:
            name = r.get("player")
            if name and r.get("rec_yds_p50_matchup") is not None:
                out[name] = {
                    "median": float(r["rec_yds_p50_matchup"]),
                    "p90": float(r.get("rec_yds_p90_matchup") or r["rec_yds_p50_matchup"]),
                    "source": "spatial_impact",
                }
        return out
    rec_path = os.path.join(spatial_dir, f"{gid}.sp.json")
    if os.path.exists(rec_path):
        data = json.load(open(rec_path))
        out = {}
        for rec in data.get("records", []):
            if rec.get("market") == "rec_yds" and rec.get("mode") == "matchup" and rec.get("scenario") == "unconditional":
                dist = rec.get("distribution") or {}
                name = rec.get("player_name")
                if name and dist.get("p50") is not None:
                    out[name] = {
                        "median": float(dist["p50"]),
                        "p90": float(dist.get("p90") or dist["p50"]),
                        "source": "spatial_records",
                    }
        return out
    return {}


def extract_sim_projections(fz: Dict) -> Dict[str, Dict]:
    """Best-effort extraction of median/P90 from a frozen sim_v7 packet."""
    out: Dict[str, Dict] = {}
    for side in fz.get("meta", {}).get("players", {}).values():
        for p in side:
            name = p.get("name") or p.get("player_name")
            if not name:
                continue
            stats = p.get("stats") or p.get("projections") or {}
            med = stats.get("rec_yds_median") or stats.get("rec_yds_p50") or stats.get("median")
            p90 = stats.get("rec_yds_p90") or stats.get("p90")
            if med is not None:
                out[name] = {"median": float(med), "p90": float(p90 or med), "source": "sim_v7_meta"}
    for rec in fz.get("records", []):
        if rec.get("market") in ("rec_yds", "receiving_yards") and rec.get("scenario", "unconditional") == "unconditional":
            dist = rec.get("distribution") or {}
            name = rec.get("player_name") or rec.get("player")
            if name and dist.get("p50") is not None:
                out[name] = {"median": float(dist["p50"]), "p90": float(dist.get("p90") or dist["p50"]), "source": "sim_v7_records"}
    return out


def get_defense_scheme(gid: str) -> Optional[Dict]:
    """Infer opponent defense from game_id if possible (simple team code match)."""
    # game_id format typically includes teams, e.g. CIN_CLE or similar. Best-effort.
    for code in DEFENSE_SCHEME:
        if code in gid.upper():
            return DEFENSE_SCHEME[code]
    return None


def apply_scheme_adjustment(tier: str, scheme: Optional[Dict], edge: float, p90_edge: float) -> Tuple[str, str]:
    """Return (lean_modifier, reason_suffix) based on tier + scheme."""
    if not scheme or scheme.get("man_rate", 0) < 0.40:
        return "", ""
    man_rate = scheme["man_rate"]
    if tier == "explosive" and man_rate >= 0.45:
        # Slight boost for isolated deep opportunities vs high-man.
        if p90_edge > 15:
            return "exceed_boost", " (explosive vs high-man: isolated deep upside)"
        return "", " (explosive vs high-man: watch deep help)"
    if tier == "volume_alpha" and man_rate >= 0.45:
        # Volume holds but intermediate yards can be tighter.
        return "", " (volume alpha vs high-man: target share holds, yards tighter)"
    if tier in ("slot_possession", "complementary"):
        return "", " (slot/possession vs high-man: short routes remain available)"
    return "", ""


def flag_receiver(name: str, proj_median: Optional[float], proj_p90: Optional[float],
                  line: Optional[float], profile: Dict, source: str = "none",
                  scheme: Optional[Dict] = None) -> Dict:
    if line is None or proj_median is None:
        return {"lean": "unknown", "reason": "missing line or projection", "source": source}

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

    mod, suffix = apply_scheme_adjustment(tier, scheme, edge, p90_edge)
    if mod == "exceed_boost" and lean != "exceed":
        lean = "exceed"
        reason = "scheme-adjusted: " + reason
    reason += suffix

    return {
        "lean": lean,
        "reason": reason,
        "tier": tier,
        "edge_median": round(edge, 1),
        "edge_p90": round(p90_edge, 1),
        "source": source,
        "scheme_man_rate": scheme.get("man_rate") if scheme else None,
    }


def score_slate(frozen_dir: str, spatial_dir: Optional[str] = None) -> List[Dict]:
    results = []
    for path in glob.glob(os.path.join(frozen_dir, "*.sim_v7.json")):
        if path.endswith("residual.json"):
            continue
        gid = os.path.basename(path).split(".")[0]
        fz = json.load(open(path))
        prices = load_prices(path)

        proj = load_spatial_projections(spatial_dir, gid)
        if not proj:
            proj = extract_sim_projections(fz)

        scheme = get_defense_scheme(gid)

        names = set()
        for tm, plist in fz.get("meta", {}).get("players", {}).items():
            for p in plist:
                if p.get("role") in ("SKILL", "QB"):
                    n = p.get("name") or p.get("player_name") or p.get("gsis")
                    if n:
                        names.add(n)
        names.update(p for p, _ in prices.keys())
        names.update(proj.keys())

        for name in sorted(names):
            profile = LAST12.get(name, {"tier": "complementary"})
            lines = prices.get((name, "rec_yds"), [])
            line = max(lines) if lines else None
            pinfo = proj.get(name, {})
            flag = flag_receiver(
                name,
                pinfo.get("median"),
                pinfo.get("p90"),
                line,
                profile,
                source=pinfo.get("source", "none"),
                scheme=scheme,
            )
            results.append({
                "game_id": gid,
                "player": name,
                "line": line,
                "median": pinfo.get("median"),
                "p90": pinfo.get("p90"),
                **flag,
            })
    return results


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frozen", required=True, help="Directory containing *.sim_v7.json + prices files")
    ap.add_argument("--spatial", default=None, help="Optional spatial output dir (*.sp_impact.json / *.sp.json)")
    ap.add_argument("--out", default="runs/receiver_tier_flags.json")
    args = ap.parse_args()
    os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
    flags = score_slate(args.frozen, args.spatial)
    json.dump(flags, open(args.out, "w"), indent=2)
    print(f"Wrote {len(flags)} receiver flags to {args.out}")
    leans = {}
    for f in flags:
        leans[f["lean"]] = leans.get(f["lean"], 0) + 1
    print("Leans:", leans)


if __name__ == "__main__":
    main()
