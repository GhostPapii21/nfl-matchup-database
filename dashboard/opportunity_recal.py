"""Recalibrated chances for the Opportunity tab (Nov 29, 2026).

The simulation's chance at 70/80/90/100+ yards goes through one fitted logistic layer:

    logit(p_new) = const + a*logit(p_sim) + b*ln(raw projected targets or carries) + c*snap share (last 8 games)
                   + d*(last-3 snap share - that) [+ e*ln(targets per snap) for pass catchers]

Weights: dashboard/opportunity_recal.json (2024-2026). Tested in research/opportunity_fixes_2026-11-29: fitted on
2024-25, it beat the simulation on 2026 at every threshold for receivers and backs (Brier and log loss), and on the
weeks 10-12 boards as they stood before kickoff. Snap share carries the gain (z 2.0-5.0): players on the field more get
more than their target or carry share says. Quarterback-vs-blitz and pressure terms and a pure volume term were tested
and did not help, so they are not here. Research only.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

PATH = Path(__file__).resolve().parent / "opportunity_recal.json"
EPS = 1e-4


def load(path: Path | None = None) -> dict | None:
    try:
        return json.loads((path or PATH).read_text())
    except (OSError, ValueError):
        return None


def _logit(p: float) -> float:
    p = min(max(p, EPS), 1 - EPS)
    return math.log(p / (1 - p))


def adjust(weights: dict, kind: str, p_sim: dict, raw_volume: float, snap_w: float | None, snap_l3: float | None,
           tps_w: float | None = None) -> dict:
    """{threshold: recalibrated chance} for the thresholds the weights carry and `p_sim` has (keys as strings)."""
    W = weights["thresholds"][kind]
    fill = W["fill"]
    sw = snap_w if snap_w is not None else fill["snap_w"]
    sl = (snap_l3 if snap_l3 is not None else sw) - sw
    out = {}
    for t, spec in W.items():
        if t == "fill" or p_sim.get(t) is None:
            continue
        c = spec["coef"]
        z = (c["const"] + c["logit_p"] * _logit(p_sim[t]) + c["ln_volume"] * math.log(max(raw_volume, 0.5))
             + c["snap_share"] * sw + c["snap_last3_minus_window"] * sl)
        if "ln_targets_per_snap" in c:
            z += c["ln_targets_per_snap"] * math.log(max(tps_w if tps_w is not None else fill["tps_w"], 0.01))
        out[t] = round(1 / (1 + math.exp(-z)), 3)
    return out


def _norm(n: str) -> str:
    import re
    return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", (n or "").lower()))


def snap_features(snaps, team: str, name: str, before_week: int, log: list | None = None, window: int = 8) -> dict:
    """Snap share over his last `window` games before `before_week` and over the last 3, plus targets per snap from his
    board game log ({week, targets}). Names are matched within the team (snap counts carry PFR ids, not GSIS)."""
    if snaps is None or not len(snaps):
        return {}
    s = snaps[(snaps.team == team) & (snaps.week < before_week) & (snaps.game_type == "REG")] if "game_type" in snaps else snaps[(snaps.team == team) & (snaps.week < before_week)]
    s = s[s.player.map(_norm) == _norm(name)].sort_values("week").tail(window)
    if len(s) < 3:
        return {}
    out = {"snap_w": float(s.offense_pct.mean()), "snap_l3": float(s.tail(3).offense_pct.mean())}
    if log:
        tg = {x.get("week"): x.get("targets", 0) for x in log}
        n = float(s.offense_snaps.sum())
        if n > 0:
            out["tps_w"] = sum(tg.get(w, 0) for w in s.week) / n
    return out


def attach(side: dict, snaps, week: int, weights: dict | None = None) -> None:
    """Replaces each pass catcher's 70/80/90/100+ chances with the recalibrated ones (the simulation's own are kept as
    `yards_sim`), keeping the table monotone. Applied only to the kinds listed in the weights' `apply`: backs passed the
    2026 backtest but not the weeks 10-12 board check, so they keep the simulation (see the research README)."""
    W = weights or load()
    opp = side.get("opportunity") or {}
    if not W or not isinstance(opp, dict):
        return
    logs = {r.get("player_id"): r.get("log") for r in ((side.get("roles") or {}).get("receivers") or [])}
    for kind, key, vol in (("rec", "receivers", "targets_raw"), ("rush", "rushers", "carries_raw")):
        if kind not in W.get("apply", []):
            continue
        for e in opp.get(key) or []:
            tab, raw = e.get("yards"), (e.get("sim") or {}).get(vol)
            if e.get("status") or not tab or not raw:
                continue
            f = snap_features(snaps, side.get("offense"), e.get("player"), week, logs.get(e.get("player_id")))
            new = adjust(W, kind, tab, raw, f.get("snap_w"), f.get("snap_l3"), f.get("tps_w"))
            if not new:
                continue
            e["yards_sim"] = dict(tab)
            t2 = dict(tab)
            t2.update(new)
            keys = sorted(t2, key=lambda k: int(k))
            for i in range(1, len(keys)):           # monotone: a higher line can never be likelier
                t2[keys[i]] = min(t2[keys[i]], t2[keys[i - 1]])
            for i in range(len(keys) - 2, -1, -1):
                t2[keys[i]] = max(t2[keys[i]], t2[keys[i + 1]])
            e["yards"] = t2
            e["recal"] = {"snap_share": round(f["snap_w"], 3) if "snap_w" in f else None,
                          "snap_share_last3": round(f["snap_l3"], 3) if "snap_l3" in f else None,
                          "basis": "simulation recalibrated with snap share (dashboard/opportunity_recal.py)"}
