"""Research-only exact repricing of saved native SIM V7 draws.

A bin records the floor of twice a native value, population in the bin,
and exact equality at the bin's lower endpoint. This retains all strict
comparisons and ties at integer and half-unit lines without saving draws.
No smoothing, rounding of simulated yards, or cross-trial additions.
"""
from __future__ import annotations

import argparse
import json
import math
from decimal import Decimal, InvalidOperation
from pathlib import Path

import numpy as np

SCHEMA = "sim-v7-native-half-grid-counts/1"


def require_fresh_output(directory, game_id):
    """The opt-in exporter never overwrites an existing forecast for this game."""
    if any(Path(directory).glob(f"{game_id}.*")):
        raise FileExistsError(f"exact-market output already exists for {game_id}; choose a new output directory")


def encode(values, *, stat_basis="native_model"):
    x = np.asarray(values, dtype=np.float64)
    if x.ndim != 1 or not np.isfinite(x).all() or (np.abs(x) > 2**40).any():
        raise ValueError("expected finite one-dimensional native market draws")
    if not len(x):
        return None
    twice = x * 2
    floors = np.floor(twice)
    bins, counts = np.unique(floors.astype(np.int64), return_counts=True)
    at, at_count = np.unique(floors[twice == floors].astype(np.int64), return_counts=True)
    ties = dict(zip(at.tolist(), at_count.tolist()))
    return {"schema": SCHEMA, "n": len(x), "stat_basis": stat_basis,
            "integer_support": bool((x == np.floor(x)).all()),
            "bins": [[b, n, ties.get(b, 0)] for b, n in zip(bins.tolist(), counts.tolist())]}


def retained(enabled, values, *, stat_basis="native_model"):
    if not enabled:
        return {}
    histogram = encode(values, stat_basis=stat_basis)
    return {"exact_market_counts": histogram} if histogram else {}


def half_grid(line):
    if isinstance(line, bool):
        raise ValueError("expected an integer or half-unit line")
    try:
        x = Decimal(str(line))
        if not x.is_finite() or abs(x) > 2**40:
            raise ValueError("invalid line")
        twice = x * 2
        if twice != twice.to_integral_value():
            raise ValueError("expected an integer or half-unit line")
        return int(twice)
    except (InvalidOperation, TypeError) as exc:
        raise ValueError("invalid line") from exc


def count_at(histogram, line):
    h = histogram
    if not isinstance(h, dict) or h.get("schema") != SCHEMA:
        raise ValueError("native market counts unavailable")
    total = h.get("n")
    if (type(total) is not int or total <= 0 or not isinstance(h.get("bins"), list)
            or type(h.get("integer_support")) is not bool or not isinstance(h.get("stat_basis"), str)):
        raise ValueError("invalid count population")
    at = half_grid(line)
    under, push, n, previous = 0, 0, 0, None
    for row in h["bins"]:
        if (not isinstance(row, list) or len(row) != 3 or any(type(x) is not int for x in row)):
            raise ValueError("invalid count row")
        b, count, tie = row
        if (count <= 0 or not 0 <= tie <= count or (previous is not None and previous >= b)
                or (h["integer_support"] and (b % 2 or count != tie))):
            raise ValueError("invalid count distribution")
        if b < at:
            under += count
        elif b == at:
            push = tie
        n += count
        previous = b
    if n != total:
        raise ValueError("population does not match count receipt")
    return {"over": n - under - push, "under": under, "push": push, "n": n}


def price(histogram, line, *, side, american=None, tie_rule="push"):
    """Compute exact native probabilities and optional net units / unit risked.

    A tie is refunded by default. Moneyline settlement must be selected
    explicitly by the caller according to the book's market rules; a 3-way
    tie is the equality side. No freshness/market-rule verification here.
    """
    if side not in {"over", "under", "equal"} or tie_rule not in {"push", "loss"}:
        raise ValueError("invalid settlement inputs")
    c = count_at(histogram, line)
    win = c["push"] if side == "equal" else c[side]
    push = c["push"] if side != "equal" and tie_rule == "push" else 0
    lose = c["n"] - win - push
    probabilities = {"win": win / c["n"], "loss": lose / c["n"], "push": push / c["n"]}
    result = {"research_only": True, "projection_ready": False, "counts": c,
              "probabilities": probabilities, "stat_basis": histogram["stat_basis"],
              "integer_support": histogram["integer_support"], "ev_per_unit": None,
              "book_settlement_verified": False}
    if not histogram["integer_support"]:
        result["settlement_note"] = "Native noninteger draws; integer-stat sportsbook pushes are not established."
    if american is not None:
        if type(american) is not int or abs(american) < 100 or abs(american) > 1_000_000:
            raise ValueError("expected an integer American quote with magnitude at least 100")
        payout = american / 100 if american > 0 else 100 / -american
        ev = (win * payout - lose) / c["n"]
        if not math.isfinite(ev):
            raise ValueError("invalid EV")
        result.update(american=american, ev_per_unit=ev)
    return result


def main(argv=None):
    ap = argparse.ArgumentParser(description="Reprice verified *native model* counts for research, not sportsbook acceptance")
    ap.add_argument("artifact")
    ap.add_argument("--market", required=True)
    ap.add_argument("--method", required=True)
    ap.add_argument("--scenario", default="unconditional")
    ap.add_argument("--player")
    ap.add_argument("--team")
    ap.add_argument("--mode")
    ap.add_argument("--line", required=True, help="native stat threshold (for a home -3.5 spread use home_margin > 3.5)")
    ap.add_argument("--side", required=True, choices=("over", "under", "equal"))
    ap.add_argument("--tie-rule", choices=("push", "loss"), help="required for moneyline or pick-em at home margin 0")
    ap.add_argument("--american", type=int)
    a = ap.parse_args(argv)
    try:
        boundary = half_grid(a.line)
    except ValueError as exc:
        ap.error(str(exc))
    if a.market == "home_margin" and boundary == 0 and a.side != "equal" and not a.tie_rule:
        ap.error("--tie-rule is required at home margin 0; use the verified book tie treatment")
    with open(a.artifact) as fp:
        doc = json.load(fp)
    matching = [r for k in ("records", "residual_records", "unconditional_records") for r in doc.get(k, [])
                if r.get("market") == a.market and r.get("method") == a.method and r.get("scenario") == a.scenario
                and r.get("player_id") == a.player and (a.team is None or r.get("team") == a.team)
                and (a.mode is None or r.get("mode") == a.mode)]
    if len(matching) != 1 or not matching[0].get("exact_market_counts"):
        print(json.dumps({"status": "UNAVAILABLE", "projection_ready": False}))
        return 2
    result = price(matching[0]["exact_market_counts"], a.line, side=a.side, american=a.american, tie_rule=a.tie_rule or "push")
    print(json.dumps({"status": "EXACT_NATIVE_MODEL_ONLY", **result}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
