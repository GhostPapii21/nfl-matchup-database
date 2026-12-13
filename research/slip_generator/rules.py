"""Hard exclusions, gates, game-script alignment, alt-line selection and Kelly staking (shadow)."""
from __future__ import annotations

import re

from .odds import to_decimal

CFG = {
    "banned_markets": {"passing_yards", "pass_yds", "pts_reb", "points_rebounds"},  # passing yards stay off NFL slips
    "rb_rush_markets": {"rushing_yards", "rush_yds", "rush_rec_yards", "rush_attempts"},
    "rb_min_carry_share": 0.50,
    "model_suspect_yards": 12.0,            # model median 12+ yd off the line = MODEL-SUSPECT
    "yardage_markets": {"receiving_yards", "rushing_yards", "rush_rec_yards"},
    "exclude_flags_regex": r"(?i)questionable|doubtful|\bout\b|model-suspect|inactive",
    "exclude_verdict_regex": r"(?i)^cut",
    "min_leg_p": 0.55, "min_leg_edge": 0.02,
    "strong_read_edge": 0.06, "strong_read_gap": 0.15,
    "safe_alt_min_p": 0.75, "safe_alt_min_edge": 0.01, "above_min_p": 0.45,
    "max_legs_per_game": 3,
}
KELLY = {"full": 1.0, "half": 0.5, "quarter": 0.25, "eighth": 0.125}
RISK_WARNINGS = [
    "RESEARCH ONLY: no NFL cash until NFL-49 and NFL-56 pass. Stakes below are hypothetical sizing for comparison.",
    "Full Kelly is extremely volatile: expect drawdowns of 50%+ of bankroll even with a true edge.",
    "Kelly is very sensitive to model error: overstating p by a few points turns a positive stake into a losing bet. "
    "Fractional Kelly (quarter or less) is the safer research default.",
    "Parlay payouts here are the product of best single-leg prices; books price SGPs lower, so real EV is lower.",
    "Hard stake cap applies after Kelly; correlation inputs are quarantined (not adopted) lessons.",
]


def exclusion_reasons(c: dict) -> list:
    r = []
    mkt = c.get("market", "")
    if mkt in CFG["banned_markets"]:
        r.append(f"banned market {mkt}: passing yards never go on NFL slips")
    if c.get("kind", "prop") == "prop" and c.get("position") == "RB" and mkt in CFG["rb_rush_markets"]:
        cs = c.get("carry_share")
        if cs is None:
            r.append("RB carry share unknown (rule needs >= 50%)")
        elif cs < CFG["rb_min_carry_share"]:
            r.append(f"RB carry share {cs:.0%} < 50%: don't play")
    if c.get("verdict") and re.search(CFG["exclude_verdict_regex"], c["verdict"]):
        r.append(f"vet verdict {c['verdict']}")
    bad = [f for f in c.get("flags", []) if re.search(CFG["exclude_flags_regex"], f)]
    if bad:
        r.append("flag: " + "; ".join(bad))
    if c.get("kind", "prop") == "prop":
        med, line = c.get("median"), c.get("line")
        if mkt in CFG["yardage_markets"] and med is not None and line is not None and abs(med - line) >= CFG["model_suspect_yards"]:
            r.append(f"MODEL-SUSPECT: median {med} is {abs(med - line):.1f} yd off line {line} (>= 12)")
        g = c.get("gates") or {}
        if g.get("three_of_four") is not True:
            r.append("3-of-4 model gate " + ("failed" if g.get("three_of_four") is False else "unknown (unknown is not a pass)"))
        if g.get("current_qb") is not True:
            r.append("current-QB filter " + ("failed" if g.get("current_qb") is False else "unknown (unknown is not a pass)"))
    if c.get("p_hit") is None and not c.get("alts") and c.get("p10") is None:
        r.append("no model probability")
    return r


def weather_flags(c: dict) -> list:
    """Weather is flag-only: it never changes p, line or selection, and never cuts a leg."""
    w = c.get("weather")
    return [f"weather flag only (no number changed): {w}"] if w else []


def script_needs(leg: dict) -> set:
    k, side, team = leg.get("kind", "prop"), leg.get("side"), leg.get("team")
    if k == "total":
        return {"pace_high"} if side == "over" else {"pace_low"}
    if k in ("spread", "moneyline"):
        return {f"lead:{side}"}
    if side == "under":
        return {"anti:pace_high"}
    need = {"anti:pace_low"} if leg.get("market") in CFG["yardage_markets"] | {"receptions"} else set()
    if leg.get("position") == "RB" and leg.get("market") in CFG["rb_rush_markets"] and team:
        need.add(f"lead:{team}")
    return need


def script_conflicts(legs: list) -> list:
    """One script per game: legs in the same game must not need incompatible game flows."""
    out, by = [], {}
    for l in legs:
        by.setdefault(l.get("game_id"), []).append(l)
    for g, ls in by.items():
        needs = set().union(*[script_needs(l) for l in ls]) if ls else set()
        leads = {n.split(":", 1)[1] for n in needs if n.startswith("lead:")}
        if len(leads) > 1:
            out.append(f"{g}: legs need different teams to lead ({sorted(leads)})")
        for a, b in (("pace_high", "pace_low"), ("pace_high", "anti:pace_high"), ("pace_low", "anti:pace_low")):
            if a in needs and b in needs:
                out.append(f"{g}: script conflict {a} vs {b}")
    return out


def select_rung(c: dict, rungs: list, mode: str = "auto") -> tuple:
    """rungs: [{line, kind main|alt, p, fair_p|None, best_american|None}]. Returns (rung, explanation).
    Alt or above-the-line rungs are used ONLY on a strong read (model vs line + gates passed)."""
    main = next((r for r in rungs if r["kind"] == "main"), None)
    if main is None or main.get("p") is None:
        return None, "no main-line model probability"

    def edge(r):
        ref = r.get("fair_p")
        return None if ref in (None, "unknown") or r.get("p") is None else r["p"] - ref
    e = edge(main)
    gap = None
    if c.get("median") is not None and c.get("line"):
        gap = (c["median"] - c["line"]) / c["line"] * (1 if c.get("side") != "under" else -1)
    strong = e is not None and e >= CFG["strong_read_edge"] and (gap is None or gap >= CFG["strong_read_gap"])
    if not strong or mode == "main" or c.get("kind", "prop") != "prop":
        return main, ("main line" + (f"; read not strong (edge {e:+.3f})" if e is not None else "; fair price unknown"))
    alts = [r for r in rungs if r["kind"] == "alt" and r.get("p") is not None and edge(r) is not None]
    over = c.get("side") != "under"
    safer = [r for r in alts if (r["line"] < main["line"]) == over and r["p"] >= CFG["safe_alt_min_p"] and edge(r) >= CFG["safe_alt_min_edge"]]
    above = [r for r in alts if (r["line"] > main["line"]) == over and r["p"] >= CFG["above_min_p"] and edge(r) >= e]
    if mode in ("auto", "safe") and safer:
        r = max(safer, key=lambda r: (r["p"], edge(r)))
        return r, f"strong read (edge {e:+.3f}, median gap {gap if gap is None else round(gap, 3)}): SAFE ALT {r['line']} p {r['p']:.3f} edge {edge(r):+.3f}"
    if mode in ("auto", "above") and above:
        r = max(above, key=lambda r: (edge(r), r["p"]))
        return r, f"strong read (edge {e:+.3f}): ABOVE THE LINE {r['line']} p {r['p']:.3f} edge {edge(r):+.3f}"
    return main, f"strong read (edge {e:+.3f}) but no alt rung cleared the bars: main line"


def kelly(p: float, american, bankroll: float, mode: str = "quarter", fraction: float | None = None,
          cap_pct: float = 0.01, cap_abs: float | None = None) -> dict:
    """Full or fractional Kelly on a bankroll, then a hard cap (pct of bankroll and optional absolute)."""
    d = to_decimal(american)
    b = d - 1
    full = max(0.0, (p * d - 1) / b) if b > 0 else 0.0
    mult = fraction if fraction is not None else KELLY[mode]
    raw = bankroll * full * mult
    cap = bankroll * cap_pct
    if cap_abs is not None:
        cap = min(cap, cap_abs)
    stake = min(raw, cap)
    return {"mode": mode if fraction is None else f"custom {fraction}", "kelly_full_fraction": round(full, 5),
            "multiplier": mult, "raw_stake": round(raw, 2), "hard_cap": round(cap, 2), "stake": round(stake, 2),
            "capped": raw > cap, "bankroll": bankroll, "label": "hypothetical research sizing; no NFL cash"}
