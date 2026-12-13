"""Correlated Leg Rules reference panel (refs NFL-106). Text comes from CORRELATED_LEG_RULES.md, the single source of truth.
Reference only: nothing here changes probabilities, stakes or exclusions.

  python -m research.slip_generator --rules        # print the panel (terminal box)
"""
from __future__ import annotations

import itertools
import re
from pathlib import Path

RULES_PATH = Path(__file__).with_name("CORRELATED_LEG_RULES.md")


def rules_markdown() -> str:
    return RULES_PATH.read_text().strip()


def rules() -> list:
    """The five numbered rules, exactly as written in the file."""
    body = rules_markdown().split("## Rules", 1)[1].split("\n## ", 1)[0]
    return [re.sub(r"^\d+\.\s+", "", ln.strip()) for ln in body.splitlines() if re.match(r"^\d+\.\s", ln.strip())]


def md_panel() -> str:
    return "<details open>\n<summary><b>Correlated Leg Rules</b></summary>\n\n" + rules_markdown() + "\n\n</details>\n"


def terminal_box(width: int = 104) -> str:
    lines = rules_markdown().splitlines()
    inner = width - 4
    out = ["┌" + "─" * (width - 2) + "┐", "│ " + "CORRELATED LEG RULES".ljust(inner) + " │", "├" + "─" * (width - 2) + "┤"]
    for ln in lines:
        if ln.startswith("# ") or ln.startswith("|"):
            continue
        if ln.startswith("## "):
            ln = ln[3:].upper()
        s = re.sub(r"\*|`", "", ln)
        if not s.strip():
            out.append("│ " + " " * inner + " │"); continue
        while len(s) > inner:
            cut = s.rfind(" ", 0, inner) if s.rfind(" ", 0, inner) > 0 else inner
            out.append("│ " + s[:cut].ljust(inner) + " │"); s = "   " + s[cut:].lstrip()
        out.append("│ " + s.ljust(inner) + " │")
    out.append("└" + "─" * (width - 2) + "┘")
    return "\n".join(out)


def with_md_panel(md: str) -> str:
    return md_panel() + "\n" + md


def tax_ratio(sgp_decimal, straight_decimals: list):
    """Correlation tax = SGP decimal price / product of the straight (single-leg) decimal prices. None if any is missing."""
    if sgp_decimal in (None, "unknown") or not straight_decimals or any(d in (None, "unknown") for d in straight_decimals):
        return None
    prod = 1.0
    for d in straight_decimals:
        prod *= float(d)
    return float(sgp_decimal) / prod if prod else None


def annotate(legs: list, sgp_price=None, straight_prices=None) -> dict:
    """Reference-only per-slip notes. Input legs: dicts as built by generator/mirror. Returns text flags; touches no number."""
    flags = []
    same = {}
    for l in legs:
        same.setdefault(l.get("game_id"), []).append(l)
    for g, ls in same.items():
        if g is not None and len(ls) > 3:
            flags.append(f"Rule 2: SGP group in {g} has {len(ls)} legs from the same game (> 3)")
    neg = []
    for a, b in itertools.combinations(legs, 2):
        if a.get("game_id") != b.get("game_id"):
            continue
        for x, y in ((a, b), (b, a)):
            kx, ky = x.get("kind", "prop"), y.get("kind", "prop")
            if kx == "prop" and x.get("position") == "RB" and x.get("market") in ("rushing_yards", "rush_rec_yards") and x.get("side") == "over":
                if ky == "total" and y.get("side") == "under":
                    neg.append(f"RB1 rush over + game total under: {x.get('label')} / {y.get('label')}")
                if ky == "prop" and y.get("position") == "RB" and y.get("market") in ("rushing_yards", "rush_rec_yards") \
                        and y.get("side") == "over" and x.get("team") != y.get("team"):
                    neg.append(f"opposing RBs both over: {x.get('label')} / {y.get('label')}")
                if ky == "prop" and y.get("position") == "QB" and y.get("team") == x.get("team") and y.get("side") == "over":
                    neg.append(f"QB over + own RB1 rush over: {x.get('label')} / {y.get('label')}")
            if kx == "total" and x.get("side") == "under" and ky == "prop" and y.get("side") == "over" \
                    and y.get("market") in ("receiving_yards", "receptions"):
                neg.append(f"game under + receiving over (star over trap): {x.get('label')} / {y.get('label')}")
        if a.get("player") and a.get("player") == b.get("player"):
            neg.append(f"same-player stack: {a.get('label')} / {b.get('label')}")
    seen, keys = [], set()
    for n in neg:  # the same pair found from both directions is one flag
        head, _, pair = n.partition(": ")
        k = (head, frozenset(pair.split(" / ")))
        if k not in keys:
            keys.add(k); seen.append(n)
    flags += [f"Rule 5: known negative pair - {n}" for n in seen]
    ratio = tax_ratio(sgp_price, straight_prices or [])
    if ratio is None:
        tax = "unknown (no SGP price / straight prices supplied; payout is the product of best single-leg prices)"
    else:
        tax = f"{ratio:.3f}" + (" - steep: below ~70% of the independent price (rule 4)" if ratio < 0.70 else "")
    return {"flags": flags, "correlation_tax_ratio": tax,
            "note": "reference only: annotations do not change probabilities, stakes or exclusions"}
