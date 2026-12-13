"""Correlation-adjusted joint hit rate (shadow).

Pair correlations come from the slip_construction lane of the lesson store (SGP study pairs, research/sgp_correlation,
loaded walk-forward through learning.lessons_loader: only lessons with evidence dated before the slate). Those
lessons are QUARANTINED / proposed rules, not adopted: every number built on them is labelled shadow.
Conversion: credited lift (lower CI95 if >1, upper CI95 if <1, else 1, capped at max_pairwise_lift) -> latent rho at
the 0.5/0.5 marginals the study used (tetrachoric) -> Gaussian copula over the slip's actual leg probabilities.
Pair lifts are never multiplied together. Unknown pairs are independent (rho 0) and flagged.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from learning.lessons_loader import load_lessons, slip_pair
from research.sgp_correlation.correlation import gaussian_copula_joint, tetrachoric_rho

ROLES = ("QB1", "R1", "R2", "RB1")
PM = {"receiving_yards": "rec_yds", "receptions": "rec", "rushing_yards": "rush_yds", "anytime_td": "td",
      "passing_yards": "pass_yds"}
RULES = json.loads((Path(__file__).resolve().parents[1] / "sgp_correlation" / "generator_rules.json").read_text())


def _player_key(leg):
    role, m = leg.get("role"), PM.get(leg.get("market"))
    if role not in ROLES or not m:
        return None
    return f"ev_{role}_td" if m == "td" else f"ev_{role}_{m}_med"


def keys_and_signs(a, b):
    """(key_a, key_b, sign) or None. sign=-1 when exactly one side is inverted (under, or the other team)."""
    ta, tb = a.get("kind", "prop"), b.get("kind", "prop")
    if ta == "prop" and tb == "prop":
        ka, kb = _player_key(a), _player_key(b)
        if not ka or not kb:
            return None
        if a.get("team") and b.get("team") and a["team"] != b["team"]:
            kb = "opp_" + kb
        s = (-1 if a.get("side") == "under" else 1) * (-1 if b.get("side") == "under" else 1)
        return ka, kb, s
    if ta != "prop" and tb != "prop":
        return None  # team-vs-team (e.g. side + total): not in the study -> independent, flagged
    p, t = (a, b) if ta == "prop" else (b, a)
    kp = _player_key(p)
    if not kp:
        return None
    s = -1 if p.get("side") == "under" else 1
    if t["kind"] == "total":
        kt = "ev_game_total_over" if t.get("side") == "over" else "ev_game_total_under"
    elif t["kind"] in ("spread", "moneyline"):
        kt = "ev_team_cover" if t["kind"] == "spread" else "ev_team_win"
        if t.get("side") != p.get("team"):
            s = -s
    else:
        return None
    return kp, kt, s


def _lookup(ka, kb, as_of, store_path=None):
    cands = [x for x in load_lessons(as_of, "slip_construction", store_path=store_path)
             if x.get("source_kind") == "sgp_pair" and set(x["scope"]["legs"]) == {ka, kb}]
    plain = [x for x in cands if not any(w in x["condition"]["pair"] for w in ("favored", "underdog", " at "))]
    x = (plain or cands or [None])[0]
    if x is None:
        hit = slip_pair(ka, kb, as_of, store_path=store_path)
        return None if hit is None else {"id": hit["id"], "ci": hit["evidence"].get("ci"), "status": hit["status"]}
    return {"id": x["id"], "ci": x["evidence"]["ci"], "status": x["status"]}


def pair_info(a, b, as_of, store_path=None) -> dict:
    if a.get("player") and a.get("player") == b.get("player"):
        return {"rho": 0.0, "exclude": True, "note": "same-player stack = one bet priced twice: never stack"}
    if a.get("game_id") != b.get("game_id"):
        return {"rho": 0.0, "exclude": False, "note": "different games: independent"}
    ks = keys_and_signs(a, b)
    if ks is None:
        return {"rho": 0.0, "exclude": False, "unknown": True, "note": "pair not in SGP study (role/market unknown): independent, flagged"}
    ka, kb, s = ks
    hit = _lookup(ka, kb, as_of, store_path)
    if hit is None:
        return {"rho": 0.0, "exclude": False, "unknown": True, "note": f"no walk-forward lesson for {ka} x {kb}: independent, flagged"}
    lo, hi = hit["ci"]
    lift = lo if lo > 1 else (hi if hi < 1 else 1.0)
    lift = min(lift, RULES.get("max_pairwise_lift", 1.6))
    if lift < 1 and s > 0:
        return {"rho": float(tetrachoric_rho(0.5, 0.5, 0.25 * lift)), "exclude": True, "lesson": hit["id"], "lift_credited": lift,
                "note": f"negative correlation (lift CI {lo}-{hi} < 1): proposed hard exclusion"}
    rho = 0.0 if lift == 1.0 else float(tetrachoric_rho(0.5, 0.5, 0.25 * lift)) * s
    return {"rho": rho, "exclude": False, "lesson": hit["id"], "lesson_status": hit["status"], "lift_credited": lift,
            "sign": s, "note": f"{ka} x {kb}: credited lift {lift} (CI {lo}-{hi}), latent rho {rho:+.3f}"}


def joint(legs, as_of, n=200_000, store_path=None, seed=20261212) -> dict:
    """Joint hit probability with and without correlation. legs need p (model hit prob)."""
    k = len(legs)
    R = np.eye(k)
    notes, excluded, unknown = [], [], 0
    for i in range(k):
        for j in range(i + 1, k):
            info = pair_info(legs[i], legs[j], as_of, store_path)
            if info.get("exclude"):
                excluded.append(f"{legs[i].get('label')} + {legs[j].get('label')}: {info['note']}")
            unknown += bool(info.get("unknown"))
            if info["rho"] and not info.get("exclude"):
                notes.append(info["note"])
            R[i, j] = R[j, i] = 0.0 if info.get("exclude") else info["rho"]
    p = [float(l["p"]) for l in legs]
    indep = float(np.prod(p))
    if not np.any(R - np.eye(k)):
        return {"p_independent": indep, "p_correlated": indep, "se": 0.0, "lift": 1.0, "notes": notes,
                "excluded_pairs": excluded, "unknown_pairs": unknown, "method": "independent (no credited pair)"}
    res = gaussian_copula_joint(p, R, n=n, seed=seed)
    pc = min(res["p_joint"], RULES.get("max_slip_lift_vs_independent", 2) * indep)
    return {"p_independent": indep, "p_correlated": pc, "se": res["se"], "lift": pc / indep if indep else None,
            "notes": notes, "excluded_pairs": excluded, "unknown_pairs": unknown,
            "method": f"Gaussian copula, {n} seeded draws, quarantined SGP lessons (shadow)"}
