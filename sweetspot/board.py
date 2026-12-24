"""Sweet-spot board: every engine number at line-15 / -10 / +10 / +15 (receptions -2 / -1 / +1 / +2) with a calibrated
confidence, band tags, and tiered slips of legs from different games.

    python -m sweetspot.board --reads live_reads_2026_w14.csv [--engine-col proj_med] [--quotes quotes_props.csv.gz] --out DIR

--reads needs columns game_id, player, market (rec_yds, rush_yds, receptions, combined_yds), line, and the engine median
column (proj_med by default: postgame_review.live output works as is; any engine works). Optional p_over_main (FanDuel no-vig
P(over main line)); with --quotes it is filled from saved FanDuel quotes, together with FanDuel's alt-over price nearest
each rung (within 3 yards; receptions exact).

Tiered slips (Rico 12-07): every market stays in. For each player the leg is the over rung CLOSEST to the line whose
confidence still reaches --min-conf. Markets the model reads well keep legs near the line; markets it reads poorly are
pushed down to safer rungs automatically. Slips take the strongest legs first, one leg per game. FanDuel's alt ladders
sell overs only, so the slip legs are overs; unders are listed on the board (the main-line under is the only one you can bet).
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np
import pandas as pd

from sweetspot.confidence import PROVISIONAL, RUNGS, band, break_even, confidence

FD_MARKET = {"rec_yds": "player_receiving_yards", "rush_yds": "player_rushing_yards", "receptions": "player_receptions",
             "combined_yds": "player_rush_rec_yards"}
# lowest rungs worth listing: FanDuel's ladders start at 5+/10+ yards and 1+/2+ catches; anything under is not a real leg
MIN_THRESHOLD = {"rec_yds": 9.5, "rush_yds": 9.5, "combined_yds": 9.5, "receptions": 1.5}
SLIP_HAIRCUT = 0.93  # measured: slips hit ~0.93x the product of their legs' reads (2,000 sampled 3- and 4-leg slips)


def _norm(s: str) -> str:
    s = str(s).lower().replace(".", "").replace("'", "").replace("-", " ")
    for suf in (" jr", " sr", " iii", " ii", " iv"):
        s = s.removesuffix(suf)
    return " ".join(s.split())


def fanduel_lookup(quotes_path: str, game_ids) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Last pre-kick FanDuel quotes: (main no-vig p_over per player-market, alt-over prices)."""
    q = pd.read_csv(quotes_path)
    q = q[(q.book == "fanduel") & q.pregame & q.game_id.isin(set(game_ids))]
    q = q[pd.to_datetime(q.snapshot_utc, utc=True) < pd.to_datetime(q.kickoff_utc, utc=True)]
    q = q.sort_values("snapshot_utc")
    q["nk"] = q.player.map(_norm)
    main = q[~q.alt].groupby(["game_id", "market", "nk", "selection"]).tail(1)
    w = main.pivot_table(index=["game_id", "market", "nk", "line"], columns="selection", values="american", aggfunc="last").reset_index()
    w = w.dropna(subset=["over", "under"]) if {"over", "under"} <= set(w.columns) else w.iloc[0:0]
    if len(w):
        po = w.over.map(break_even)
        pu = w.under.map(break_even)
        w["p_over_main"] = po / (po + pu)
        w["bal"] = (w.p_over_main - .5).abs()
        w = w.sort_values("bal").groupby(["game_id", "market", "nk"]).head(1)
    alt = q[q.alt & (q.selection == "over")].groupby(["game_id", "market", "nk", "line"]).tail(1)
    return (w[["game_id", "market", "nk", "line", "p_over_main"]] if len(w) else pd.DataFrame(columns=["game_id", "market", "nk", "line", "p_over_main"]),
            alt[["game_id", "market", "nk", "line", "american"]])


def rung_label(market: str, k: int) -> str:
    return "main line" if k == 0 else f"line{'+' if k > 0 else ''}{k}"


def build_board(reads: pd.DataFrame, engine_col: str = "proj_med", quotes: str | None = None) -> pd.DataFrame:
    R = reads.copy()
    R = R[R.market.isin(RUNGS)].reset_index(drop=True)
    R["nk"] = R.player.map(_norm)
    R["fd_market"] = R.market.map(FD_MARKET)
    alt = None
    if quotes:
        main, alt = fanduel_lookup(quotes, R.game_id.unique())
        R = R.merge(main.rename(columns={"market": "fd_market", "line": "fd_main_line"}), on=["game_id", "fd_market", "nk"],
                    how="left", suffixes=("_in", ""))
        if "p_over_main_in" in R:
            R["p_over_main"] = R.p_over_main_in.fillna(R.p_over_main)
            R = R.drop(columns=["p_over_main_in"])
    if "p_over_main" not in R:
        R["p_over_main"] = np.nan
    rows = []
    for mk, g in R.groupby("market"):
        for k in RUNGS[mk]:
            p = confidence(mk, g.line.values, k, p_over_main=g.p_over_main.values, engine_median=g[engine_col].values)
            for (_, r), pi in zip(g.iterrows(), np.atleast_1d(p)):
                over = pi >= .5
                conf = pi if over else 1 - pi
                rows.append({"game_id": r.game_id, "player": r.player, "nk": r.nk, "team": r.get("team"), "market": mk,
                             "line": r.line, "engine": r[engine_col], "p_over_main": r.p_over_main, "k": k,
                             "rung": rung_label(mk, k), "threshold": r.line + k, "p_over": pi,
                             "side": "OVER" if over else "UNDER", "confidence": conf, "band": band(conf),
                             "provisional": mk in PROVISIONAL})
    B = pd.DataFrame(rows)
    B = B[B.threshold >= B.market.map(MIN_THRESHOLD)].reset_index(drop=True)
    B["fd_line"] = np.nan
    B["fd_price"] = np.nan
    if alt is not None and len(alt):
        A = alt.rename(columns={"market": "fd_market", "line": "fd_line_alt", "american": "fd_price_alt"})
        B["fd_market"] = B.market.map(FD_MARKET)
        M = B.reset_index().merge(A, on=["game_id", "fd_market", "nk"], how="inner")
        tol = np.where(M.market == "receptions", 0.01, 3.0)
        M = M[(M.fd_line_alt - M.threshold).abs() <= tol]
        M["d"] = (M.fd_line_alt - M.threshold).abs()
        M = M.sort_values("d").groupby("index").head(1).set_index("index")
        B.loc[M.index, "fd_line"] = M.fd_line_alt
        B.loc[M.index, "fd_price"] = M.fd_price_alt
        B = B.drop(columns=["fd_market"])
    B["fd_break_even"] = B.fd_price.map(lambda a: break_even(a) if a == a else np.nan)
    B["conf_minus_price"] = np.where(B.side == "OVER", B.confidence - B.fd_break_even, np.nan)
    B["bettable_on_fd_ladder"] = (B.side == "OVER") & (B.k != 0) | (B.k == 0)
    return B


def pick_legs(B: pd.DataFrame, min_conf: float = 0.70, max_conf: float = 1.0) -> pd.DataFrame:
    """Tiered rule: per player-market, the OVER rung closest to (or above) the line with min_conf <= confidence <= max_conf."""
    o = B[(B.side == "OVER") & (B.confidence >= min_conf) & (B.confidence <= max_conf)]
    o = o.sort_values("k", ascending=False).groupby(["game_id", "player", "market"]).head(1)
    return o.sort_values("confidence", ascending=False)


def make_slips(legs: pd.DataFrame, n_legs: int = 3, n_slips: int = 5) -> list[pd.DataFrame]:
    """Strongest legs first, one leg per game, no player twice across the slips."""
    used_players, slips = set(), []
    pool = legs.copy()
    for _ in range(n_slips):
        s, games = [], set()
        for i, r in pool.iterrows():
            if r.game_id in games or r.nk in used_players:
                continue
            s.append(i)
            games.add(r.game_id)
            if len(s) == n_legs:
                break
        if len(s) < n_legs:
            break
        sl = pool.loc[s]
        used_players |= set(sl.nk)
        pool = pool.drop(index=s)
        slips.append(sl)
    return slips


def slip_confidence(sl: pd.DataFrame) -> float:
    return float(np.prod(sl.confidence.values)) * SLIP_HAIRCUT


def to_markdown(B: pd.DataFrame, slips_by_n: dict, min_conf: float, decision=()) -> str:
    md = ["# Sweet-spot board", "", *decision,
          f"Confidence = calibrated chance the player clears the rung (60-70% = sweet spot, 70%+ = strong). Slip legs: the over rung "
          f"closest to the line with confidence >= {min_conf:.0%}, one leg per game, strongest first. Slip confidence includes the "
          f"measured {SLIP_HAIRCUT:.2f}x same-day haircut. Combined yards are PROVISIONAL (no history to fit them on).", "",
          "Confidence is not profit: FanDuel prices step-down rungs heavy. A leg only pays over time when confidence beats its "
          "break-even (shown when a FanDuel price is attached).", ""]
    for n, slips in slips_by_n.items():
        md.append(f"## {n}-leg research combinations (not slips)")
        for j, sl in enumerate(slips, 1):
            md.append(f"**Combination {j}** (joint confidence {slip_confidence(sl):.0%})")
            for _, r in sl.iterrows():
                price = f", FanDuel {r.fd_line:g}+ at {int(r.fd_price):+d} (break-even {r.fd_break_even:.0%})" if r.fd_price == r.fd_price else ""
                md.append(f"- {r.player} ({r.game_id}) {r.market} over {r.threshold:g} [{r.rung}]: {r.confidence:.0%}{price}")
            md.append("")
    sw = B[(B.band == "60-70% SWEET SPOT")].sort_values("confidence", ascending=False)
    md += ["## In the 60-70% sweet spot", "", "| game | player | market | rung | side | threshold | confidence | FanDuel |", "|---|---|---|---|---|---|---|---|"]
    for _, r in sw.iterrows():
        fd = f"{r.fd_line:g}+ {int(r.fd_price):+d}" if r.fd_price == r.fd_price else ""
        md.append(f"| {r.game_id} | {r.player} | {r.market} | {r.rung} | {r.side} | {r.threshold:g} | {r.confidence:.0%} | {fd} |")
    return "\n".join(md) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--reads", required=True)
    ap.add_argument("--engine-col", default="proj_med")
    ap.add_argument("--quotes", default=None)
    ap.add_argument("--min-conf", type=float, default=0.70)
    ap.add_argument("--slips", type=int, default=5)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    R = pd.read_csv(a.reads)
    B = build_board(R, a.engine_col, a.quotes)
    legs = pick_legs(B, a.min_conf)
    slips = {n: make_slips(legs, n, a.slips) for n in (3, 4)}
    B.drop(columns=["nk"]).to_csv(out / "sweetspot_board.csv", index=False, float_format="%.3f")
    from rico_slips.eligibility import slip_section      # a slip needs the full intelligence chain; combinations here are research
    decision, tickets = slip_section(sorted(B.game_id.unique()))
    (out / "sweetspot_board.md").write_text(to_markdown(B, slips, a.min_conf, decision))
    print(f"{len(B)} player-rungs, {int((B.band == '60-70% SWEET SPOT').sum())} in the 60-70% band, "
          f"{int((B.confidence >= .7).sum())} at 70%+; {len(legs)} research legs, {len(tickets)} eligible slips -> {out}")


if __name__ == "__main__":
    main()
