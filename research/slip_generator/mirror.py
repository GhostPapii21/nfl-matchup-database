"""Mirror slip with one flip (SHADOW, refs NFL-106).

PARTIAL HEDGE / VARIANCE REDUCER - NOT ARBITRAGE.
Slip A = the original legs at book A. Slip B = the same legs at a DIFFERENT book B with exactly one leg flipped
(Over<->Under, or the other side of a spread/moneyline). At most one slip can win, and only if every shared
(non-flipped) leg hits; if any shared leg misses, BOTH lose. Prices come only from the free board; a leg or side a
book does not offer is reported unavailable (never invented).

  python -m research.slip_generator.mirror --slip slip.json --week 15 --flip auto --bankroll 500 --kelly quarter
  python -m research.slip_generator.mirror --slip slip.json --board f1.json f2.json --flip 2 --stake-a 10 --stake-b 6
"""
from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path

import numpy as np
from scipy import stats

from research.sgp_correlation.correlation import nearest_psd_corr

from . import BANNER, board, clv
from .correlation import pair_info
from .odds import to_decimal
from .rules_panel import annotate, md_panel, terminal_box
from .rules import RISK_WARNINGS, exclusion_reasons, kelly

LABEL = "PARTIAL HEDGE / VARIANCE REDUCER - NOT ARBITRAGE"
CONDITION = ("At most one slip can win, and only if ALL shared (non-flipped) legs hit. If any shared leg misses, "
             "BOTH slips lose. Slip A wins if the flip leg hits as originally written; slip B wins if it misses.")
PUSH_VOID = ("Push/void: book rules vary. A pushed/void SHARED leg is usually removed and both slips are re-priced at "
             "fewer legs (some books void a whole SGP). A pushed/void FLIP leg is usually removed from both slips, which "
             "then become the same shorter slip at two books: both can win or both lose. Check each book's rules.")


def flip_leg(leg: dict) -> dict:
    f = dict(leg)
    k, side = leg.get("kind", "prop"), leg.get("side")
    if side in ("over", "under"):
        f["side"] = "under" if side == "over" else "over"
    elif k in ("spread", "moneyline"):
        if not leg.get("opponent"):
            raise ValueError("spread/moneyline flip needs 'opponent' (the other side)")
        f["side"], f["opponent"] = leg["opponent"], side
        if k == "spread" and leg.get("line") is not None:
            f["line"] = -float(leg["line"])
    else:
        raise ValueError(f"cannot flip side {side!r}")
    if leg.get("p") is not None:
        f["p"] = round(1 - float(leg["p"]), 6)  # push probability ignored (see PUSH_VOID)
    f["label"] = f"{leg.get('player') or leg.get('team') or leg.get('game_id')} {leg['market']} {f['side']} {f.get('line')}"
    f["flipped"] = True
    return f


def choose_flip(legs: list, flip="auto") -> int:
    if flip in (None, "auto"):
        flagged = [i for i, l in enumerate(legs) if l.get("flip_candidate")]
        pool = flagged or range(len(legs))
        return min(pool, key=lambda i: (legs[i]["p"], i))
    if isinstance(flip, int) or str(flip).isdigit():
        i = int(flip)
        if not 0 <= i < len(legs):
            raise ValueError("flip index out of range")
        return i
    for i, l in enumerate(legs):
        if l.get("label") == flip or l.get("player") == flip:
            return i
    raise ValueError(f"flip leg {flip!r} not found")


def outcome(shared_results: list, flip_result: str) -> dict:
    """Settle: results 'hit'/'miss'. Returns which slip wins (A, B or none)."""
    if any(r != "hit" for r in shared_results):
        return {"A": False, "B": False, "why": "a shared leg missed: both lose"}
    return {"A": flip_result == "hit", "B": flip_result == "miss", "why": "all shared legs hit: exactly one slip wins"}


def joint_probs(shared: list, orig_flip: dict, as_of, n=200_000, seed=20261213, store_path=None) -> dict:
    legs = shared + [orig_flip]
    k = len(legs)
    R = np.eye(k)
    notes = []
    for i, j in itertools.combinations(range(k), 2):
        info = pair_info(legs[i], legs[j], as_of, store_path)
        R[i, j] = R[j, i] = 0.0 if info.get("exclude") else info["rho"]
        if info.get("exclude") or info["rho"]:
            notes.append(f"{legs[i].get('label')} x {legs[j].get('label')}: {info['note']}")
    z = np.random.default_rng(seed).multivariate_normal(np.zeros(k), nearest_psd_corr(R), size=n)
    hits = z > stats.norm.ppf(1 - np.array([float(l["p"]) for l in legs]))
    s = hits[:, :-1].all(axis=1)
    pa = float((s & hits[:, -1]).mean())
    pb = float((s & ~hits[:, -1]).mean())
    ind_s = float(np.prod([l["p"] for l in shared]))
    return {"p_shared_all_hit": float(s.mean()), "p_A": pa, "p_B": pb, "p_both_lose": 1 - pa - pb,
            "p_A_independent": ind_s * orig_flip["p"], "p_B_independent": ind_s * (1 - orig_flip["p"]),
            "correlation_notes": notes, "draws": n}


def _book_prices(quotes, idx, legs):
    """{book: [american or None per leg]} for books that quote any leg."""
    out = {}
    per_leg = [board.leg_market(quotes, idx, l, l.get("line")) for l in legs]
    books = sorted({b for m in per_leg for b in m["books"]})
    for b in books:
        out[b] = [m["books"].get(b) for m in per_leg]
    return out, per_leg


def settle_money(sa, da, sb, db) -> dict:
    win_a = sa * (da - 1) - sb
    win_b = sb * (db - 1) - sa
    return {"if_A_wins": round(win_a, 2), "if_B_wins": round(win_b, 2), "if_both_lose": round(-(sa + sb), 2)}


def build(slip: dict, quotes: list, flip="auto", book_a=None, stake_a=None, stake_b=None, bankroll=None,
          kelly_mode="quarter", cap_pct=0.01, cap_abs=None, n=200_000, store_path=None) -> dict:
    legs = [dict(l) for l in slip["legs"]]
    for l in legs:
        l["market"], _ = board.norm_market(l.get("market"))
        if l.get("kind", "prop") != "prop":
            l["market"] = l["kind"]
        l["side"] = board.norm_side(l.get("side"))
        if l.get("opponent"):
            l["opponent"] = board.norm_side(l["opponent"])
        l.setdefault("label", f"{l.get('player') or l.get('team') or l.get('game_id')} {l['market']} {l['side']} {l.get('line')}")
    excl = {l["label"]: r for l in legs if (r := exclusion_reasons(l))}
    base = {"label": LABEL, "banner": BANNER, "projection_ready": False, "nfl_cash": False, "condition": CONDITION,
            "push_void": PUSH_VOID, "example_data": bool(slip.get("example_data"))}
    if excl:
        return {**base, "status": "EXCLUDED", "excluded": excl}
    fi = choose_flip(legs, flip)
    orig = legs[fi]
    flipped = flip_leg(orig)
    shared = [l for i, l in enumerate(legs) if i != fi]
    pairs = board.pair_markets(quotes)
    idx = board.fair_lookup(pairs)
    pa_book, mk_a = _book_prices(quotes, idx, legs)
    legs_b = shared + [flipped]
    pb_book, mk_b = _book_prices(quotes, idx, legs_b)
    full_a = {b: p for b, p in pa_book.items() if all(x is not None for x in p) and (book_a in (None, b))}
    full_b = {b: p for b, p in pb_book.items() if all(x is not None for x in p)}
    unavailable = {"slip_A": {b: [legs[i]["label"] for i, x in enumerate(p) if x is None] for b, p in pa_book.items() if b not in full_a},
                   "slip_B": {b: [legs_b[i]["label"] for i, x in enumerate(p) if x is None] for b, p in pb_book.items() if b not in full_b}}
    jp = joint_probs(shared, orig, slip["as_of"], n=n, store_path=store_path)
    best = None
    for a, b in itertools.product(full_a, full_b):
        if a == b:
            continue
        da = float(np.prod([to_decimal(x) for x in full_a[a]]))
        db = float(np.prod([to_decimal(x) for x in full_b[b]]))
        ev_unit = jp["p_A"] * da + jp["p_B"] * db  # per 1 unit on each slip, returned
        if best is None or ev_unit > best[0]:
            best = (ev_unit, a, b, da, db)
    no_vig = [{"label": l["label"], "fair_p": m["fair_p"], "pinnacle_fair_p": m["pinnacle_fair_p"], "books": m["books"]}
              for l, m in zip(legs + [flipped], mk_a + [mk_b[-1]])]
    out = {**base, "flip_index": fi, "flip_rule": "manual" if flip not in (None, "auto") else "auto: lowest model p (or flip_candidate flag)",
           "original_leg": orig["label"], "flipped_leg": flipped["label"], "shared_legs": [l["label"] for l in shared],
           "no_vig_every_leg": no_vig, "probabilities": jp, "unavailable": unavailable}
    if best is None:
        out["status"] = "UNAVAILABLE"
        out["reason"] = "no pair of DIFFERENT books offers every leg of slip A and every leg of slip B (including the flipped side)"
        return out
    _, a, b, da, db = best
    if stake_a is None or stake_b is None:
        if not bankroll:
            stake_a = stake_b = 1.0
            stake_basis = "1 unit each (no stakes or bankroll given)"
        else:
            ka = kelly(jp["p_A"], round((da - 1) * 100), bankroll, kelly_mode, cap_pct=1.0)
            kb = kelly(jp["p_B"], round((db - 1) * 100), bankroll, kelly_mode, cap_pct=1.0)
            stake_a, stake_b = ka["raw_stake"], kb["raw_stake"]
            cap = bankroll * cap_pct if cap_abs is None else min(bankroll * cap_pct, cap_abs)
            tot = stake_a + stake_b
            if tot > cap and tot > 0:
                stake_a, stake_b = stake_a * cap / tot, stake_b * cap / tot
            stake_basis = f"{kelly_mode} Kelly per slip (separately), total hard-capped at {round(cap, 2)}"
    else:
        stake_basis = "user stakes"
    money = settle_money(stake_a, da, stake_b, db)
    ev = jp["p_A"] * money["if_A_wins"] + jp["p_B"] * money["if_B_wins"] + jp["p_both_lose"] * money["if_both_lose"]
    out.update(status="OK", book_A=a, book_B=b,
               rules_annotations_A=annotate(legs), rules_annotations_B=annotate(legs_b),
               slip_A={"slip_id": f"mirror-A-{a}", "book": a, "legs": [dict(l, best_book=a, best_american=x) for l, x in zip(legs, full_a[a])],
                       "decimal": round(da, 4), "stake": round(stake_a, 2), "p_win": round(jp["p_A"], 5)},
               slip_B={"slip_id": f"mirror-B-{b}", "book": b, "legs": [dict(l, best_book=b, best_american=x) for l, x in zip(legs_b, full_b[b])],
                       "decimal": round(db, 4), "stake": round(stake_b, 2), "p_win": round(jp["p_B"], 5)},
               total_stake=round(stake_a + stake_b, 2), stake_basis=stake_basis, outcomes=money,
               best_case=max(money["if_A_wins"], money["if_B_wins"]), worst_case=money["if_both_lose"],
               expected_value=round(ev, 4), risk_warnings=RISK_WARNINGS)
    return out


def to_md(o: dict) -> str:
    L = [md_panel(), f"# Mirror slip with one flip: **{o['label']}**", "", f"**{o['banner']}**", "", f"Condition: {o['condition']}", "", f"{o['push_void']}", ""]
    if o.get("example_data"):
        L.append("**EXAMPLE DATA (fixture), not real**\n")
    if o["status"] == "EXCLUDED":
        return "\n".join(L + ["Excluded legs:"] + [f"- {k}: {'; '.join(v)}" for k, v in o["excluded"].items()]) + "\n"
    L += [f"Flip: {o['original_leg']} -> {o['flipped_leg']} ({o['flip_rule']})", ""]
    if o["status"] != "OK":
        L += [f"**{o['status']}**: {o['reason']}", "", "Unavailable: " + json.dumps(o["unavailable"])]
        return "\n".join(L) + "\n"
    p = o["probabilities"]
    for k in ("slip_A", "slip_B"):
        s = o[k]
        L += [f"## {k} at {s['book']}: decimal {s['decimal']}, stake {s['stake']}, P(win) {s['p_win']}", "", "| leg | price |", "|---|---|"]
        L += [f"| {l['label']} | {l['best_american']} |" for l in s["legs"]]
        L.append("")
    L += ["## No-vig (every leg, incl. flipped side)", "", "| leg | fair p | pinnacle fair | books |", "|---|---|---|---|"]
    L += [f"| {x['label']} | {x['fair_p']} | {x['pinnacle_fair_p']} | {x['books']} |" for x in o["no_vig_every_leg"]]
    for k, nm in (("rules_annotations_A", "slip A"), ("rules_annotations_B", "slip B")):
        if o.get(k):
            ra = o[k]
            L.append(f"Correlated Leg Rules check, {nm} (reference only): correlation tax ratio {ra['correlation_tax_ratio']}"
                     + "".join(f"; {f}" for f in ra["flags"]))
    L += ["", f"P(shared all hit) {p['p_shared_all_hit']:.4f}; P(A) {p['p_A']:.4f}; P(B) {p['p_B']:.4f}; P(both lose) {p['p_both_lose']:.4f} (copula, {p['draws']} draws)",
          f"Total stake {o['total_stake']} ({o['stake_basis']}). Best case {o['best_case']}, worst case {o['worst_case']}, EV {o['expected_value']}.", "",
          "## Risk warnings"] + [f"- {w}" for w in o["risk_warnings"]]
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--rules", action="store_true", help="print the Correlated Leg Rules panel and exit")
    ap.add_argument("--slip")
    ap.add_argument("--week", type=int)
    ap.add_argument("--board", nargs="+")
    ap.add_argument("--flip", default="auto", help="auto | leg index | leg label/player")
    ap.add_argument("--book-a")
    ap.add_argument("--stake-a", type=float)
    ap.add_argument("--stake-b", type=float)
    ap.add_argument("--bankroll", type=float)
    ap.add_argument("--kelly", choices=("full", "half", "quarter", "eighth"), default="quarter")
    ap.add_argument("--max-stake-pct", type=float, default=0.01)
    ap.add_argument("--max-stake", type=float)
    ap.add_argument("--log-clv")
    ap.add_argument("--out", default=str(Path(__file__).resolve().parent / "reports"))
    ap.add_argument("--stem", default="mirror")
    a = ap.parse_args(argv)
    print(terminal_box())
    if a.rules:
        return 0
    if not a.slip:
        ap.error("--slip is required")
    from .generator import guard, now_et
    q = board.load_direct_lines(a.week, paths=a.board)["quotes"]
    o = build(json.loads(Path(a.slip).read_text()), q, a.flip, a.book_a, a.stake_a, a.stake_b, a.bankroll, a.kelly,
              a.max_stake_pct, a.max_stake)
    d = guard(Path(a.out))
    d.mkdir(parents=True, exist_ok=True)
    (d / f"{a.stem}.json").write_text(json.dumps(o, indent=1, default=str))
    (d / f"{a.stem}.md").write_text(to_md(o))
    if a.log_clv and o["status"] == "OK":
        for k in ("slip_A", "slip_B"):
            clv.log_slip(o[k], guard(Path(a.log_clv)), now_et())
    print(json.dumps({"status": o["status"], "out": str(d / a.stem)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
