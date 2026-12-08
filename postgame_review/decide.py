"""Step 5: per player, what to do with the book's number.

For each player-market with a FanDuel line, using the LEARNED (adjusted) distribution:
  TAKE_OVER / TAKE_UNDER  - main line, when EV >= threshold
  STEP_UP                 - an alt rung ABOVE the main line ("he's good for 80, not 50")
  STEP_DOWN               - an alt rung BELOW the main line (safer over, shorter price)
  PASS                    - nothing clears the bar

EV per $1 = p * decimal_odds - 1. The threshold and the alt-rung floor are chosen on
the dev weeks only and then frozen for the eval weeks (see run.py). Book prices are
FanDuel's own (the book you'd actually bet); if a scanner card is supplied, rows the
scanner also flagged (stale price vs Pinnacle) are marked PRICE+READ.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .data import norm_name
from .features import K
from .grade import p_ge


def dec(a):
    a = float(a)
    return 1 + (a / 100 if a > 0 else 100 / -a)


def options(row, q_adj, ladder: pd.DataFrame | None):
    """All priced options for one player-market: (action, line, american, p_win)."""
    out = []
    L = row["line"]
    if row.get("over_price") == row.get("over_price") and row.get("over_price") is not None:
        out.append(("TAKE_OVER", L, row["over_price"], p_ge(q_adj, L + 1e-6)))
    if row.get("under_price") == row.get("under_price") and row.get("under_price") is not None:
        out.append(("TAKE_UNDER", L, row["under_price"], 1 - p_ge(q_adj, L + 1e-6)))
    if ladder is not None and len(ladder):
        for r in ladder.itertuples():
            if abs(r.line - L) < 1:
                continue
            act = "STEP_UP" if r.line > L else "STEP_DOWN"
            out.append((act, r.line, r.american, p_ge(q_adj, r.line + 1e-6)))
    return out


def decide(W: pd.DataFrame, Q: dict, ladders: pd.DataFrame, ev_min=0.05, alt_p_min=0.25, use_adj=True) -> pd.DataFrame:
    lad = {k: g for k, g in ladders.groupby(["game_id", "player_id", "mk"])} if len(ladders) else {}
    rows = []
    for r in W[W.line.notna() & W.market.isin(["rec_yds", "receptions", "rush_yds"])].itertuples():
        q = Q.get(r.Index)
        if q is None:
            continue
        k = K[r.market]
        qa = np.clip((np.asarray(q) + k) * np.exp(r.adj if use_adj else 0.0) - k, 0, None)
        opts = options(r._asdict() | {"over_price": r.over_price, "under_price": r.under_price}, qa,
                       lad.get((r.game_id, r.player_id, r.market)))
        best = None
        for act, line, am, p in opts:
            if am != am:
                continue
            ev = p * dec(am) - 1
            if act.startswith("STEP") and p < alt_p_min:
                continue
            if best is None or ev > best[4]:
                best = (act, line, am, p, ev)
        if best is None or best[4] < ev_min:
            act, line, am, p, ev = ("PASS", r.line, np.nan, np.nan, best[4] if best else np.nan)
        else:
            act, line, am, p, ev = best
        win = np.nan
        if act in ("TAKE_OVER", "STEP_UP", "STEP_DOWN"):
            win = float(r.actual > line) if r.actual != line else np.nan
        elif act == "TAKE_UNDER":
            win = float(r.actual < line) if r.actual != line else np.nan
        rows.append(dict(season=r.season, week=r.week, game_id=r.game_id, player_id=r.player_id, team=r.team, opp=r.opp,
                         market=r.market, book_line=r.line, engine_med=r.proj_med, learned_med=float(np.median(qa)),
                         action=act, bet_line=line, american=am, p_model=p, ev=ev, actual=r.actual, win=win,
                         profit=(dec(am) - 1 if win == 1 else -1.0 if win == 0 else 0.0) if act != "PASS" else 0.0,
                         reasons_last_game=getattr(r, "reasons", "")))
    return pd.DataFrame(rows)


def ladders_with_ids(ladders: pd.DataFrame, name_to_id: dict) -> pd.DataFrame:
    l = ladders.copy()
    l["player_id"] = [name_to_id.get((s, k)) for s, k in zip(l.season, l.nkey)]
    return l[l.player_id.notna()]


def summarize(Dc: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for act, g in Dc[Dc.action != "PASS"].groupby("action"):
        g = g[g.win.notna()]
        n = len(g)
        roi = g.profit.mean() if n else np.nan
        se = g.profit.std(ddof=1) / np.sqrt(n) if n > 1 else np.nan
        rows.append(dict(action=act, n=n, hit=g.win.mean() if n else np.nan, avg_price=g.american.median(),
                         avg_p_model=g.p_model.mean(), roi=roi, roi_lo=roi - 1.96 * se, roi_hi=roi + 1.96 * se))
    return pd.DataFrame(rows)


def join_scanner(card: pd.DataFrame, Dc: pd.DataFrame) -> pd.DataFrame:
    """Mark rows where the scanner flagged a stale/soft price on the same player, market and side."""
    mk = {"player_receiving_yards": "rec_yds", "player_receptions": "receptions", "player_rushing_yards": "rush_yds"}
    c = card.assign(market=card.market.map(mk), nkey=card.player.map(norm_name))
    c = c[c.market.notna() & c.flag.astype(bool)]
    side = {"TAKE_OVER": "over", "STEP_UP": "over", "STEP_DOWN": "over", "TAKE_UNDER": "under"}
    Dc = Dc.copy()
    Dc["side"] = Dc.action.map(side)
    key = set(zip(c.game_id, c.nkey, c.market, c.selection))
    Dc["price_and_read"] = [(g, k, m, s) in key for g, k, m, s in zip(Dc.game_id, Dc.get("nkey", ""), Dc.market, Dc.side)]
    return Dc
