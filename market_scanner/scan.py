"""Market scanner (deliverable 4): de-vig the sharp book, price every soft-book quote, flag EV above a threshold.

Sharp book: Pinnacle (main line, de-vigged multiplicatively; power and Shin reported for comparison).
Soft quote on the SAME line: fair p = de-vigged sharp probability.
Soft quote on a DIFFERENT spread/total line (alt lines, half-point differences): the key-number pmf
(betmath.keynumbers) is shifted until it reproduces the sharp no-vig probability at the sharp line, then read at
the soft line (win / push / lose). Props: same line only (no validated prop distribution yet).
Every comparison uses only quotes captured at or before the soft quote (sharp quote at most MAX_SHARP_AGE_MIN
older), so the scanner can be replayed honestly over history. Nothing here places a bet.
"""
from __future__ import annotations

import math
import unicodedata
import re
from functools import lru_cache

import pandas as pd

from betmath import devig, ev_with_push, stake
from betmath import keynumbers as kn

SHARP = "pinnacle"
EV_THRESHOLD = 0.02
SUSPICIOUS_EV = 0.15          # above this a quote is more likely stale or mismatched than a real edge
MAX_SHARP_AGE_MIN = 180       # sharp quote must be this fresh relative to the soft quote
SAME_PULL_TOL_MIN = 5         # sharp quote up to 5 min AFTER the soft quote counts as the same pull
# Repricing is limited to small moves (half points, key numbers). The key-number pmf under-states central mass
# (teaser legs 4-6 pts low), so its tails are too fat and far alt lines look falsely +EV (first replay: alt spreads
# 2+ pts off the main line won 13% vs 34% predicted). Re-open only after a tail fix is validated.
MAX_LINE_GAP = {"spread": 1.5, "total": 1.5}
DEVIG_METHODS = ("multiplicative", "power", "shin")
EXCLUDED_BOOKS = {SHARP, "open", "consensus"}
GAME_MARKETS = ("moneyline", "spread", "total")


def norm_player(n) -> str | None:
    if not isinstance(n, str):
        return None
    n = unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower()
    n = re.sub(r"[.'`-]", "", n)
    n = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", n)
    return re.sub(r"\s+", " ", n).strip()


@lru_cache(maxsize=None)
def _games():
    return kn.load_games()


@lru_cache(maxsize=200000)
def _calibrated(market: str, sharp_line: float, p_a: float):
    """pmf whose decisive P(side a wins at sharp_line) equals p_a. Side a = home (spread) or over (total)."""
    if market == "spread":
        base = kn.margin_pmf(-sharp_line, _games())["pmf"]     # home margin; home laying sharp_line
        return kn.calibrate_to_market(base, sharp_line, p_a, max_shift=6, kind="side")["pmf"]
    base = kn.total_pmf(sharp_line, _games())["pmf"]
    return kn.calibrate_to_market(base, sharp_line, p_a, max_shift=6, kind="total")["pmf"]


def fair_probs(market: str, selection: str, line, sharp: dict) -> dict | None:
    """Fair win/push/lose for one soft quote given the sharp main pair {line_a, novig_a}.
    Returns None when the quote cannot be priced (line gap too large, or prop on a different line)."""
    pa = float(sharp["novig_a"])
    if market == "moneyline":
        p = pa if selection == "home" else 1 - pa
        return {"win": p, "push": 0.0, "lose": 1 - p, "method": "same_market"}
    sl = sharp["line_a"]
    if market.startswith("player_"):
        if line is None or pd.isna(line) or abs(float(line) - float(sl)) > 1e-9:
            return None
        p = pa if selection == "over" else 1 - pa
        return {"win": p, "push": 0.0, "lose": 1 - p, "method": "same_line"}
    if line is None or pd.isna(line):
        return None
    line = float(line)
    if market == "spread":
        own = sl if selection == "home" else -sl
        if abs(line - own) > MAX_LINE_GAP["spread"]:
            return None
        if abs(line - own) < 1e-9 and float(sl) != int(sl):  # same half-point line: no repricing needed
            p = pa if selection == "home" else 1 - pa
            return {"win": p, "push": 0.0, "lose": 1 - p, "method": "same_line"}
        try:
            pmf = _calibrated("spread", float(sl), round(pa, 4))
        except ValueError:
            return None
        if selection == "away":
            pmf = {-m: v for m, v in pmf.items()}
        r = kn.side_probs(pmf, line)
        return {**r, "method": "keynumber_reprice"}
    if market == "total":
        if abs(line - float(sl)) > MAX_LINE_GAP["total"]:
            return None
        if abs(line - float(sl)) < 1e-9 and float(sl) != int(sl):
            p = pa if selection == "over" else 1 - pa
            return {"win": p, "push": 0.0, "lose": 1 - p, "method": "same_line"}
        try:
            pmf = _calibrated("total", float(sl), round(pa, 4))
        except ValueError:
            return None
        r = kn.total_probs(pmf, line, selection)
        return {**r, "method": "keynumber_reprice"}
    return None


def sharp_pairs(q: pd.DataFrame) -> pd.DataFrame:
    """Sharp-book main pairs per game x market (x player) x snapshot, with no-vig side-a probability.
    Side a = home (moneyline, spread) or over (totals, props). Pre-kickoff only."""
    s = q[(q.book == SHARP) & q.pregame].copy()
    if s.empty:
        return pd.DataFrame()
    s["pkey"] = s.player.map(norm_player)
    a_sel = {"moneyline": "home", "spread": "home", "total": "over"}
    out = []
    for (gid, mk, pk, ts), x in s.groupby(["game_id", "market", s.pkey.fillna(""), "snapshot_utc"], sort=False):
        sa = a_sel.get(mk, "over")
        sb = {"home": "away", "over": "under"}[sa]
        A, B = x[x.selection == sa], x[x.selection == sb]
        best = None
        for ra in A.itertuples():
            for rb in B.itertuples():
                if mk == "moneyline":
                    pass
                elif mk == "spread":
                    if pd.isna(ra.line) or pd.isna(rb.line) or abs(rb.line + ra.line) > 1e-9:
                        continue
                elif pd.isna(ra.line) or pd.isna(rb.line) or abs(rb.line - ra.line) > 1e-9:
                    continue
                try:
                    pm = devig([ra.american, rb.american])
                except ValueError:
                    continue
                score = abs(pm[0] - 0.5) if mk != "moneyline" else 0
                if best is None or score < best[0]:
                    best = (score, ra, rb, pm)
        if best:
            _, ra, rb, pm = best
            pw = devig([ra.american, rb.american], "power")[0]
            sh = devig([ra.american, rb.american], "shin")[0]
            out.append({"game_id": gid, "market": mk, "pkey": pk or None, "snapshot_utc": ts, "kickoff_utc": ra.kickoff_utc,
                        "line_a": None if mk == "moneyline" else ra.line, "price_a": ra.american, "price_b": rb.american,
                        "novig_a": pm[0], "novig_a_power": pw, "novig_a_shin": sh})
    return pd.DataFrame(out)


def soft_quotes(q: pd.DataFrame) -> pd.DataFrame:
    s = q[~q.book.isin(EXCLUDED_BOOKS) & q.pregame & q.ts_kind.isin(["capture", "book_update"])].copy()
    s["pkey"] = s.player.map(norm_player)
    return s


def price_quotes(soft: pd.DataFrame, sharp: pd.DataFrame, threshold: float = EV_THRESHOLD) -> pd.DataFrame:
    """EV of every soft quote vs the freshest sharp pair captured no later than the soft quote (+5 min)."""
    if soft.empty or sharp.empty:
        return pd.DataFrame()
    soft = soft.copy()
    sharp = sharp.copy()
    soft["t"] = pd.to_datetime(soft.snapshot_utc, utc=True)
    sharp["t"] = pd.to_datetime(sharp.snapshot_utc, utc=True)
    soft["jkey"] = soft.game_id + "|" + soft.market + "|" + soft.pkey.fillna("")
    sharp["jkey"] = sharp.game_id + "|" + sharp.market + "|" + sharp.pkey.fillna("")
    soft["t_lookup"] = soft.t + pd.Timedelta(minutes=SAME_PULL_TOL_MIN)
    soft = soft.sort_values("t_lookup")
    sharp = sharp.sort_values("t")
    m = pd.merge_asof(soft, sharp[["jkey", "t", "line_a", "novig_a", "novig_a_power", "novig_a_shin", "price_a", "price_b"]]
                      .rename(columns={"t": "sharp_t"}), left_on="t_lookup", right_on="sharp_t", by="jkey",
                      direction="backward")
    m = m.dropna(subset=["sharp_t"])
    m["sharp_age_min"] = (m.t - m.sharp_t).dt.total_seconds() / 60
    m = m[m.sharp_age_min <= MAX_SHARP_AGE_MIN]
    rows = []
    for r in m.itertuples():
        # conservative: the quote must clear the threshold under every de-vig method (multiplicative over-rates
        # longshots; power and Shin take more margin off them)
        evs, fps = {}, {}
        for meth, pa in (("multiplicative", r.novig_a), ("power", r.novig_a_power), ("shin", r.novig_a_shin)):
            fp_m = fair_probs(r.market, r.selection, r.line, {"line_a": r.line_a, "novig_a": pa})
            if fp_m is None:
                break
            try:
                evs[meth] = ev_with_push(fp_m["win"], fp_m["push"], r.american)
            except ValueError:
                break
            fps[meth] = fp_m
        if len(evs) != 3:
            continue
        worst = min(evs, key=evs.get)
        fp, ev = fps[worst], evs[worst]
        rows.append({"game_id": r.game_id, "kickoff_utc": r.kickoff_utc, "book": r.book, "market": r.market,
                     "player": r.player, "pkey": r.pkey, "selection": r.selection, "line": r.line, "american": r.american,
                     "alt": r.alt, "snapshot_utc": r.snapshot_utc, "sharp_snapshot_utc": r.sharp_t.strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "sharp_age_min": round(r.sharp_age_min, 1), "sharp_line_a": r.line_a,
                     "sharp_price_a": r.price_a, "sharp_price_b": r.price_b, "sharp_novig_a": round(r.novig_a, 5),
                     "p_win": round(fp["win"], 5), "p_push": round(fp["push"], 5), "method": fp["method"],
                     "ev": round(ev, 5), "ev_mult": round(evs["multiplicative"], 5), "ev_power": round(evs["power"], 5),
                     "ev_shin": round(evs["shin"], 5), "devig_used": worst, "flag": threshold <= ev <= SUSPICIOUS_EV, "suspicious": ev > SUSPICIOUS_EV})
    return pd.DataFrame(rows)


def bet_card(priced: pd.DataFrame, bankroll: float = 100.0) -> pd.DataFrame:
    """One line per flagged quote (best book per game x market x selection x line), stake = 0.25 Kelly, 2% cap."""
    f = priced[priced.flag].copy()
    if f.empty:
        return f
    f = f.sort_values("ev", ascending=False).drop_duplicates(["game_id", "market", "pkey", "selection", "line"])
    f["stake"] = [round(stake(w, a, bankroll=bankroll, p_push=p), 2) for w, p, a in zip(f.p_win, f.p_push, f.american)]
    f["reasoning"] = [
        f"{b} {int(a):+d} vs Pinnacle fair {w / (w + (1 - w - p)) if (1 - p) else w:.1%} "
        f"({'same line' if m != 'keynumber_reprice' else 'repriced from Pinnacle ' + str(sl) + ' with key numbers'}); "
        f"sharp quote {age:.0f} min older"
        for b, a, w, p, m, sl, age in zip(f.book, f.american, f.p_win, f.p_push, f.method, f.sharp_line_a, f.sharp_age_min)]
    return f
