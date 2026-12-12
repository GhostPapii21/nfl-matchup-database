"""CLV tracker (deliverable 4): grade bets against the de-vigged Pinnacle close, plus actual results.

close = the last Pinnacle main pair saved strictly before kickoff (`close_lag_min` says how stale it is; only games
that have kicked off count). The close must be a later snapshot than the one the bet was priced from; otherwise the bet
gets clv_status "close_not_after_bet" and no CLV (it would only echo the flagged edge). CLV for a bet at its own line: if the close is on a different spread/total line the
key-number pmf is re-calibrated to the close and read at the bet's line. Props: same line only.
Results: game lines from nflverse scores; props from nflverse play-by-play (receiving yards, receptions, rushing
yards) mapped to full names through the weekly rosters.
"""
from __future__ import annotations

import glob
import math
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from betmath import american_to_decimal, clv
from market_scanner.scan import fair_probs

ROOT = Path(__file__).resolve().parents[1]


def closes(sharp: pd.DataFrame, now: str | None = None) -> pd.DataFrame:
    now = now or datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    s = sharp[sharp.kickoff_utc <= now].sort_values("snapshot_utc")
    c = s.groupby(["game_id", "market", s.pkey.fillna("")]).tail(1).copy()
    c["close_lag_min"] = (pd.to_datetime(c.kickoff_utc) - pd.to_datetime(c.snapshot_utc)).dt.total_seconds() / 60
    return c


def grade_clv(bets: pd.DataFrame, close: pd.DataFrame) -> pd.DataFrame:
    c = close.assign(pk=close.pkey.fillna("")).set_index(["game_id", "market", "pk"])
    out = []
    for b in bets.itertuples():
        key = (b.game_id, b.market, b.pkey if isinstance(b.pkey, str) else "")
        row = b._asdict()
        if key not in c.index:
            out.append({**row, "clv_status": "no_close"})
            continue
        cl = c.loc[key]
        # a close must come after the bet decision (soft quote and the sharp quote it was priced from); otherwise
        # "CLV" just re-measures the edge we flagged against the same Pinnacle snapshot
        sharp_t = getattr(b, "sharp_snapshot_utc", None)
        decided = max(str(b.snapshot_utc), str(sharp_t) if isinstance(sharp_t, str) else "")
        if str(cl.snapshot_utc) <= decided:
            out.append({**row, "clv_status": "close_not_after_bet", "close_snapshot_utc": cl.snapshot_utc})
            continue
        fp = fair_probs(b.market, b.selection, b.line, {"line_a": cl.line_a, "novig_a": cl.novig_a})
        if fp is None:
            out.append({**row, "clv_status": "close_not_comparable"})
            continue
        r = clv(b.american, fp["win"], fp["push"])
        out.append({**row, "clv_status": "ok", "close_snapshot_utc": cl.snapshot_utc, "close_lag_min": round(cl.close_lag_min, 1), "close_line_a": cl.line_a,
                    "close_novig_a": round(cl.novig_a, 5), "p_close_win": round(fp["win"], 5),
                    "clv_prob_points": round(r["prob_points"], 5), "clv_pct": round(r["pct"], 5),
                    "beat_close": bool(r["beat_close"])})
    return pd.DataFrame(out)


def player_results(season: int = 2026) -> pd.DataFrame:
    """Per game x player: receiving_yards, receptions, rushing_yards from the newest saved play-by-play."""
    import re
    pbp_files = sorted(glob.glob(str(ROOT / f"data/historical/nflverse/pbp_{season}_w1_*_pulled_*.parquet")),
                       key=lambda f: (int(re.search(r"_w1_(\d+)_", f).group(1)), f))  # most weeks, then newest pull
    if not pbp_files:
        return pd.DataFrame()
    pbp = pd.read_parquet(pbp_files[-1], columns=["game_id", "receiver_player_id", "rusher_player_id", "complete_pass",
                                                  "receiving_yards", "rushing_yards", "play_type", "two_point_attempt"])
    pbp = pbp[pbp.two_point_attempt != 1]
    rec = pbp[pbp.receiver_player_id.notna()].groupby(["game_id", "receiver_player_id"]).agg(
        receiving_yards=("receiving_yards", "sum"), receptions=("complete_pass", "sum")).reset_index().rename(
        columns={"receiver_player_id": "gsis"})
    rush = pbp[pbp.rusher_player_id.notna()].groupby(["game_id", "rusher_player_id"]).agg(
        rushing_yards=("rushing_yards", "sum")).reset_index().rename(columns={"rusher_player_id": "gsis"})
    res = rec.merge(rush, on=["game_id", "gsis"], how="outer").fillna(0)
    ros = sorted(glob.glob(str(ROOT / f"data/historical/nflverse/roster_weekly_{season}*.parquet")))
    names = pd.concat([pd.read_parquet(f, columns=["gsis_id", "full_name"]) for f in ros]).drop_duplicates("gsis_id")
    res = res.merge(names.rename(columns={"gsis_id": "gsis"}), on="gsis", how="left")
    from market_scanner.scan import norm_player
    res["pkey"] = res.full_name.map(norm_player)
    return res


def grade_results(bets: pd.DataFrame, results: pd.DataFrame, players: pd.DataFrame | None = None) -> pd.DataFrame:
    r = results.set_index("game_id")
    pl = players.set_index(["game_id", "pkey"]) if players is not None and not players.empty else None
    outcome = []
    for b in bets.itertuples():
        res = None
        if b.game_id in r.index and not pd.isna(r.loc[b.game_id, "home_score"]):
            g = r.loc[b.game_id]
            margin = g.home_score - g.away_score
            pts = g.home_score + g.away_score
            if b.market == "moneyline":
                v = margin if b.selection == "home" else -margin
                res = "win" if v > 0 else "push" if v == 0 else "lose"
            elif b.market == "spread":
                v = (margin if b.selection == "home" else -margin) + b.line
                res = "win" if v > 0 else "push" if v == 0 else "lose"
            elif b.market == "total":
                v = (pts - b.line) * (1 if b.selection == "over" else -1)
                res = "win" if v > 0 else "push" if v == 0 else "lose"
        if b.market.startswith("player_") and pl is not None and (b.game_id, b.pkey) in pl.index:
            stat = pl.loc[(b.game_id, b.pkey), b.market.replace("player_", "")]
            if isinstance(stat, pd.Series):
                stat = stat.iloc[0]
            v = (stat - b.line) * (1 if b.selection == "over" else -1)
            res = "win" if v > 0 else "push" if v == 0 else "lose"
        outcome.append(res)
    out = bets.copy()
    out["result"] = outcome
    out["profit"] = [None if o is None else (american_to_decimal(a) - 1 if o == "win" else 0.0 if o == "push" else -1.0)
                     for o, a in zip(outcome, out.american)]
    return out


def summarize(g: pd.DataFrame, by: list[str] | None = None) -> pd.DataFrame:
    """Mean CLV (prob points and %), share beating the close, flat-stake ROI with a 95% CI, sample sizes."""
    def agg(x):
        c = x[x.clv_status == "ok"]
        s = x.dropna(subset=["profit"])
        n = len(s)
        roi = s.profit.mean() if n else float("nan")
        sd = s.profit.std(ddof=1) if n > 1 else float("nan")
        half = 1.96 * sd / math.sqrt(n) if n > 1 else float("nan")
        return pd.Series({"bets": len(x), "n_clv": len(c),
                          "clv_pts": c.clv_prob_points.mean() * 100 if len(c) else float("nan"),
                          "clv_pct": c.clv_pct.mean() * 100 if len(c) else float("nan"),
                          "beat_close": c.beat_close.mean() * 100 if len(c) else float("nan"),
                          "n_graded": n, "win_rate": (s.result == "win").mean() * 100 if n else float("nan"),
                          "roi": roi * 100, "roi_lo": (roi - half) * 100, "roi_hi": (roi + half) * 100,
                          "mean_ev_at_bet": x.ev.mean() * 100})
    if by:
        return g.groupby(by).apply(agg).round(2)
    return agg(g).to_frame("all").T.round(2)
