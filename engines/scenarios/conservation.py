"""Opportunity and game-clock conservation audit, trial by trial, on stored realizations.

Every check is an identity or a hard bound that a real NFL game obeys. A check that cannot be evaluated because
the engine does not produce the quantity is reported as "not_produced" (never as a pass).

Opportunity (per team, per trial)
  targets_conserved        sum of player targets == team targets (incl. the OTHER bucket)
  carries_conserved        sum of player carries == team designed rushes
  targets_le_pass_att      targets <= official pass attempts
  pass_att_le_dropbacks_plus_spikes  official attempts include spikes, dropbacks do not
  rz_le_possessions        red-zone trips <= possessions
  td_le_possessions        offensive TDs <= possessions
  third_conv_le_att        third-down conversions <= third-down attempts
Clock / possessions (per trial)
  clock_total              home TOP + away TOP <= 3600 s + 600 s regular-season OT (1 s float tolerance)
  possession_alternation   |home possessions - away possessions| <= 3 (2024-26 real games: gap 0/1/2/3 =
                           45.5/45.2/8.6/0.7%, never 4; onside kicks, safeties, half boundaries)
  plays_in_range           team offensive plays within [25, 100]
Routes are not checked: no free 2026 route participation exists, and the engines do not simulate routes.
"""
from __future__ import annotations

import numpy as np

OT_SECONDS = 600.0
ROUTES_NOTE = "routes not simulated: no free 2026 route participation data (stated, not inferred)"


def _rate(ok):
    ok = np.asarray(ok, bool)
    return dict(pass_rate=float(ok.mean()), violations=int((~ok).sum()), n=int(ok.size))


def audit_dooe(z: dict) -> dict:
    out = {}
    for side in ("h", "a"):
        g = lambda k: z[f"dooe_{side}_{k}"]  # noqa: E731
        out[side] = {
            "targets_conserved": _rate(g("p_targets").sum(1) == g("targets")),
            "carries_conserved": _rate(g("p_carries").sum(1) == g("designed")),
            "targets_le_pass_att": _rate(g("targets") <= g("pass_att")),
            "pass_att_le_dropbacks_plus_spikes": _rate(g("pass_att") <= g("dropbacks") + g("spikes")),
            "rz_le_possessions": _rate(g("rz_poss") <= g("possessions")),
            "td_le_possessions": _rate(g("off_td") <= g("possessions")),
            "third_conv_le_att": _rate(g("third_conv") <= g("third_att")),
            "plays_in_range": _rate((g("plays") >= 25) & (g("plays") <= 100)),
        }
    out["game"] = {
        "clock_total": _rate(z["dooe_h_top_sec"] + z["dooe_a_top_sec"] <= 3600.0 + OT_SECONDS + 1.0),
        "possession_alternation": _rate(np.abs(z["dooe_h_possessions"] - z["dooe_a_possessions"]) <= 3),
        "possession_gap_ge2_share": float((np.abs(z["dooe_h_possessions"] - z["dooe_a_possessions"]) >= 2).mean()),
    }
    return out


def audit_sp(z: dict) -> dict:
    out = {}
    for side in ("h", "a"):
        out[side] = {
            "targets_conserved": _rate(z[f"sp_{side}_p_targets"].sum(1) == z[f"sp_{side}_targets"]),
            "carries_conserved": _rate(z[f"sp_{side}_p_carries"].sum(1) == z[f"sp_{side}_designed"]),
        }
    out["game"] = {"clock_total": "not_produced", "possession_alternation": "not_produced"}
    return out


def audit_bp(z: dict) -> dict:
    if "bp_p_targets" not in z:
        return {}
    return {"game": {"non_negative_player_lines": _rate((z["bp_p_targets"] >= 0).all(1) & (z["bp_p_carries"] >= 0).all(1)),
                     "team_totals": "not_produced (blueprint stores player boxes and points only)"}}


def audit_game(z: dict) -> dict:
    res = {"dooe": audit_dooe(z), "sp": audit_sp(z), "routes": ROUTES_NOTE}
    b = audit_bp(z)
    if b:
        res["bp"] = b
    return res


def failures(a: dict, path=()) -> list:
    """Flatten an audit into the list of checks with at least one violating trial."""
    bad = []
    for k, v in a.items():
        if isinstance(v, dict) and "violations" in v:
            if v["violations"]:
                bad.append(("/".join(path + (k,)), v["violations"], v["n"]))
        elif isinstance(v, dict):
            bad += failures(v, path + (k,))
    return bad
