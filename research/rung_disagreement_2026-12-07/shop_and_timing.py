"""Three cheaper ideas, graded on results: (A) best price across books, (B) Pinnacle vs FanDuel disagreement,
(C) early price vs the last price before kickoff (open -> close), including players dropped before kickoff.

python research/rung_disagreement_2026-12-07/shop_and_timing.py --data /tmp/bt --out /tmp/bt/rd

Data: odds-history quotes_props (PR 214), 2026 weeks 3-13, pre-kickoff quotes only. Results from the pbp player table.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.dirname(__file__))
from common import be, cluster_boot, dec, ll, norm, wilson  # noqa: E402

MK = {"player_receiving_yards": "rec_yds", "player_rushing_yards": "rush_yds", "player_receptions": "receptions"}
PGCOL = {"rec_yds": "rec_yds", "rush_yds": "rush_yds", "receptions": "rec"}


def load(a):
    q = pd.read_csv(f"{a.data}/quotes_props.csv.gz")
    q = q[q.pregame & (q.season == 2026) & q.market.isin(MK)].copy()
    q["market"] = q.market.map(MK)
    q["nkey"] = q.player.map(norm)
    pg = pd.read_parquet(f"{a.data}/out/player_games.parquet")
    pg = pg[pg.season == 2026].assign(nkey=lambda d: d.name.map(norm))
    act = pd.concat([pg[["game_id", "nkey"]].assign(market=m, actual=pg[c].values) for m, c in PGCOL.items()])
    return q, act.drop_duplicates(["game_id", "nkey", "market"])


def grade(df, line_col, price_col, side):
    w = np.where(side == "over", df.actual > df[line_col], df.actual < df[line_col])
    push = df.actual == df[line_col]
    prof = np.where(push, 0.0, np.where(w, dec(df[price_col]) - 1, -1.0))
    return w.astype(int), push, prof


def shopping(q, act):
    last = q.sort_values("snapshot_utc").groupby(["game_id", "nkey", "market", "book", "selection", "alt", "line"]).tail(1)
    snap_last = last.groupby(["game_id", "book"]).snapshot_utc.transform("max")
    last = last[last.snapshot_utc == snap_last]                     # each book's final pre-kickoff pull for the game
    main = last[~last.alt]
    # two-sided offers only (a book's main line has both an over and an under at the same number)
    sides = main.groupby(["game_id", "nkey", "market", "book", "line"]).selection.transform("nunique")
    main = main[sides == 2]
    nl = main.groupby(["game_id", "nkey", "market", "book"]).line.transform("nunique")
    main = main[nl == 1]
    rows = []
    for side in ("over", "under"):
        s = main[main.selection == side]
        fd = s[s.book == "fanduel"][["game_id", "nkey", "market", "line", "american"]].rename(columns={"line": "fd_line", "american": "fd_price"})
        oth = s[s.book != "fanduel"].merge(fd, on=["game_id", "nkey", "market"])
        oth["be_diff"] = be(oth.american) - be(oth.fd_price)
        better_line = np.where(side == "over", oth.line < oth.fd_line, oth.line > oth.fd_line)
        # an offer counts as better only if it is clearly not worse: same number at a better price, or a better
        # number at a price no more than 2.5 implied points dearer (a half point is worth ~2-3 pts near the middle)
        oth["ok"] = ((oth.line == oth.fd_line) & (oth.be_diff < 0)) | (better_line & (oth.be_diff <= 0.025))
        oth = oth[oth.ok].assign(k1=lambda d: np.where(side == "over", d.line, -d.line), k2=lambda d: d.be_diff)
        best = oth.sort_values(["k1", "k2"]).groupby(["game_id", "nkey", "market"]).head(1)
        best = best[["game_id", "nkey", "market", "book", "line", "american"]].rename(columns={"book": "best_book", "line": "best_line", "american": "best_price"})
        m = fd.merge(best, on=["game_id", "nkey", "market"], how="left").merge(act, on=["game_id", "nkey", "market"])
        m["side"] = side
        m["shop_better"] = m.best_line.notna()
        m["better_number"] = m.shop_better & (m.best_line != m.fd_line)
        m["shop_line"] = np.where(m.shop_better, m.best_line, m.fd_line)
        m["shop_price"] = np.where(m.shop_better, m.best_price, m.fd_price)
        m["shop_book"] = np.where(m.shop_better, m.best_book, "fanduel")
        m["fd_win"], m["fd_push"], m["fd_profit"] = grade(m, "fd_line", "fd_price", side)
        m["shop_win"], m["shop_push"], m["shop_profit"] = grade(m, "shop_line", "shop_price", side)
        rows.append(m)
    M = pd.concat(rows, ignore_index=True)
    out = []
    for (mk, side), g in M.groupby(["market", "side"]):
        dl, dh = cluster_boot(g, lambda d: d.shop_profit.mean() - d.fd_profit.mean(), n=300)
        out.append({"market": mk, "side": side, "props": len(g), "games": g.game_id.nunique(),
                    "share_other_book_better": g.shop_better.mean(), "share_better_number": g.better_number.mean(),
                    "fd_hit": g.fd_win[~g.fd_push].mean(), "shop_hit": g.shop_win[~g.shop_push].mean(),
                    "fd_roi": g.fd_profit.mean(), "shop_roi": g.shop_profit.mean(),
                    "gain_pts": g.shop_profit.mean() - g.fd_profit.mean(), "gain_lo": dl, "gain_hi": dh,
                    "top_books": g[g.shop_better].shop_book.value_counts().head(3).to_dict()})
    # alt rungs: FanDuel vs DraftKings at the same threshold
    alt = last[last.alt & (last.selection == "over") & last.book.isin(["fanduel", "draftkings"])]
    p = alt.pivot_table(index=["game_id", "nkey", "market", "line"], columns="book", values="american", aggfunc="last").dropna().reset_index()
    p = p.merge(act, on=["game_id", "nkey", "market"])
    p["win"] = (p.actual > p.line).astype(int)
    p["best"] = np.where(dec(p.draftkings) > dec(p.fanduel), p.draftkings, p.fanduel)
    p["fd_profit"] = np.where(p.win == 1, dec(p.fanduel) - 1, -1.0)
    p["best_profit"] = np.where(p.win == 1, dec(p.best) - 1, -1.0)
    p["fd_be"], p["dk_be"] = be(p.fanduel), be(p.draftkings)
    alt_res = {"rungs": len(p), "games": int(p.game_id.nunique()), "dk_better_share": float((dec(p.draftkings) > dec(p.fanduel)).mean()),
               "avg_be_gap_pts_fd_minus_dk": float((p.fd_be - p.dk_be).mean()), "hit": float(p.win.mean()),
               "fd_roi": float(p.fd_profit.mean()), "best_of_two_roi": float(p.best_profit.mean())}
    if len(p) > 20:
        alt_res["gain_lo"], alt_res["gain_hi"] = cluster_boot(p, lambda d: d.best_profit.mean() - d.fd_profit.mean(), n=300)
    return pd.DataFrame(out), alt_res, M


def pinnacle_vs_fd(q, act):
    last = q[~q.alt].sort_values("snapshot_utc").groupby(["game_id", "nkey", "market", "book", "selection"]).tail(1)
    two = last.pivot_table(index=["game_id", "nkey", "market", "book"], columns="selection", values=["line", "american"], aggfunc="last")
    two.columns = [f"{a}_{b}" for a, b in two.columns]
    two = two.dropna().reset_index()
    two = two[two.line_over == two.line_under]
    po, pu = be(two.american_over), be(two.american_under)
    two["nv_over"] = po / (po + pu)
    fd = two[two.book == "fanduel"].set_index(["game_id", "nkey", "market"])
    pn = two[two.book == "pinnacle"].set_index(["game_id", "nkey", "market"])
    j = fd.join(pn, lsuffix="_fd", rsuffix="_pn", how="inner").reset_index()
    j = j[j.line_over_fd == j.line_over_pn].merge(act, on=["game_id", "nkey", "market"])
    j = j[j.actual != j.line_over_fd]
    j["over_win"] = (j.actual > j.line_over_fd).astype(int)
    j["gap"] = j.nv_over_pn - j.nv_over_fd
    j["side"] = np.where(j.gap > 0, "over", "under")
    j["side_win"] = np.where(j.side == "over", j.over_win, 1 - j.over_win)
    j["fd_price"] = np.where(j.side == "over", j.american_over_fd, j.american_under_fd)
    j["fd_fair"] = np.where(j.side == "over", j.nv_over_fd, 1 - j.nv_over_fd)
    j["profit"] = np.where(j.side_win == 1, dec(j.fd_price) - 1, -1.0)
    j["size"] = pd.cut(j.gap.abs(), [0, 0.02, 0.04, 0.07, 1], labels=["0-2", "2-4", "4-7", "7+"], include_lowest=True)
    rows = []
    for s, g in j.groupby("size", observed=True):
        lo, hi = wilson(int(g.side_win.sum()), len(g))
        rows.append({"pinnacle_minus_fd_pts": s, "props": len(g), "games": g.game_id.nunique(), "fd_fair": g.fd_fair.mean(),
                     "hit": g.side_win.mean(), "lo": lo, "hi": hi, "roi_at_fd": g.profit.mean()})
    res = {"props": len(j), "games": int(j.game_id.nunique()), "ll_fd_novig": ll(j.nv_over_fd, j.over_win),
           "ll_pinnacle_novig": ll(j.nv_over_pn, j.over_win)}
    return pd.DataFrame(rows), res


def open_close(q, act):
    """FanDuel main lines and alt rungs: first saved pre-kickoff quote vs last."""
    fd = q[(q.book == "fanduel")].copy()
    fd["h_before"] = (pd.to_datetime(fd.kickoff_utc) - pd.to_datetime(fd.snapshot_utc)).dt.total_seconds() / 3600
    main = fd[~fd.alt & (fd.selection == "over")]
    und = fd[~fd.alt & (fd.selection == "under")][["game_id", "nkey", "market", "snapshot_utc", "line", "american"]]
    main = main.merge(und, on=["game_id", "nkey", "market", "snapshot_utc", "line"], suffixes=("", "_u"))
    po, pu = be(main.american), be(main.american_u)
    main["nv_over"] = po / (po + pu)
    g = main.sort_values("snapshot_utc").groupby(["game_id", "nkey", "market"])
    O = g.first().add_prefix("open_")
    C = g.last().add_prefix("close_")
    oc = O.join(C).reset_index()
    oc = oc[oc.open_h_before - oc.close_h_before >= 12]               # at least 12 h between first and last save
    game_last = fd.groupby("game_id").snapshot_utc.max()
    oc["on_board_at_close"] = oc.close_snapshot_utc.values == game_last.reindex(oc.game_id).values
    oc = oc.merge(act, on=["game_id", "nkey", "market"], how="left")
    oc["played"] = oc.actual.notna()
    oc["line_move"] = oc.close_line - oc.open_line
    oc["move_pct"] = oc.line_move / oc.open_line.clip(lower=1)
    pl = oc[oc.played & oc.on_board_at_close].copy()
    for t in ("open", "close"):
        pl[f"{t}_over_win"] = (pl.actual > pl[f"{t}_line"]).astype(int)
        pl[f"{t}_push"] = pl.actual == pl[f"{t}_line"]
    # if you bet the side the line later moved toward, at the open (hindsight: shows what the move is worth)
    mv = pl[pl.line_move != 0].copy()
    mv["side"] = np.where(mv.line_move > 0, "over", "under")
    mv["open_side_win"] = np.where(mv.side == "over", mv.actual > mv.open_line, mv.actual < mv.open_line).astype(int)
    mv["close_side_win"] = np.where(mv.side == "over", mv.actual > mv.close_line, mv.actual < mv.close_line).astype(int)
    oo = pl[~pl.open_push & ~pl.close_push]
    res = {
        "player_markets_with_12h_spread": len(oc), "games": int(oc.game_id.nunique()),
        "median_hours_open_before_ko": float(oc.open_h_before.median()),
        "median_hours_close_before_ko": float(oc.close_h_before.median()),
        "dropped_before_close_share": float((~oc.on_board_at_close).mean()),
        "did_not_play_share (no stat row)": float((~oc.played).mean()),
        "dropped_and_did_not_play_share": float((~oc.on_board_at_close & ~oc.played).mean()),
        "on_board_at_close_but_did_not_play": float((oc.on_board_at_close & ~oc.played).mean()),
        "line_moved_share": float((pl.line_move != 0).mean()),
        "abs_move_median_when_moved": float(pl.line_move[pl.line_move != 0].abs().median()),
        "moved_15pct_or_more_share": float((pl.move_pct.abs() >= 0.15).mean()),
        "log_loss_open_novig": ll(oo.open_nv_over, oo.close_over_win * 0 + (oo.actual > oo.open_line)),
        "log_loss_close_novig": ll(oo.close_nv_over, (oo.actual > oo.close_line).astype(int)),
        "over_hit_at_open_line": float(oo.open_over_win.mean()), "over_hit_at_close_line": float(oo.close_over_win.mean()),
        "n_graded": len(oo),
        "hindsight_bet_toward_move": {"n": len(mv), "hit_at_open": float(mv.open_side_win.mean()),
                                      "hit_at_close": float(mv.close_side_win.mean())},
    }
    by_mk = oc.groupby("market").agg(n=("played", "size"), dropped=("on_board_at_close", lambda s: 1 - s.mean()),
                                    no_play=("played", lambda s: 1 - s.mean()),
                                    moved=("line_move", lambda s: (s.fillna(0) != 0).mean()),
                                    med_abs_move=("line_move", lambda s: s.abs().median())).reset_index()
    # alt rungs: same threshold, first vs last price
    alt = fd[fd.alt & (fd.selection == "over")]
    ga = alt.sort_values("snapshot_utc").groupby(["game_id", "nkey", "market", "line"])
    A = ga.first()[["american", "h_before"]].add_prefix("open_").join(ga.last()[["american", "h_before"]].add_prefix("close_")).reset_index()
    A = A[A.open_h_before - A.close_h_before >= 12].merge(act, on=["game_id", "nkey", "market"])
    A["win"] = (A.actual > A.line).astype(int)
    A["open_be"], A["close_be"] = be(A.open_american), be(A.close_american)
    A["open_profit"] = np.where(A.win == 1, dec(A.open_american) - 1, -1.0)
    A["close_profit"] = np.where(A.win == 1, dec(A.close_american) - 1, -1.0)
    A["shorter"] = A.close_be > A.open_be + 0.01
    A["longer"] = A.close_be < A.open_be - 0.01
    alt_res = {"rungs": len(A), "games": int(A.game_id.nunique()), "price_shortened_share": float(A.shorter.mean()),
               "price_lengthened_share": float(A.longer.mean()), "hit": float(A.win.mean()),
               "open_be": float(A.open_be.mean()), "close_be": float(A.close_be.mean()),
               "roi_all_at_open": float(A.open_profit.mean()), "roi_all_at_close": float(A.close_profit.mean()),
               "ll_open": ll(A.open_be, A.win), "ll_close": ll(A.close_be, A.win),
               "shortened_rungs_hit_vs_open_be": [float(A[A.shorter].win.mean()), float(A[A.shorter].open_be.mean())],
               "lengthened_rungs_hit_vs_open_be": [float(A[A.longer].win.mean()), float(A[A.longer].open_be.mean())]}
    if len(A) > 50:
        alt_res["roi_open_minus_close_lo_hi"] = cluster_boot(A, lambda d: d.open_profit.mean() - d.close_profit.mean(), n=300)
    return res, by_mk, alt_res, oc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/tmp/bt")
    ap.add_argument("--out", default="/tmp/bt/rd")
    a = ap.parse_args()
    q, act = load(a)
    res = {}
    shop, alt_res, M = shopping(q, act)
    shop.to_csv(f"{a.out}/shopping_main.csv", index=False)
    res["shopping_alt_fd_vs_dk"] = alt_res
    pv, pres = pinnacle_vs_fd(q, act)
    pv.to_csv(f"{a.out}/pinnacle_vs_fd.csv", index=False)
    res["pinnacle_vs_fd"] = pres
    oc_res, by_mk, alt_oc, oc = open_close(q, act)
    by_mk.to_csv(f"{a.out}/open_close_by_market.csv", index=False)
    oc.to_csv(f"{a.out}/open_close_rows.csv", index=False)
    res["open_close_main"] = oc_res
    res["open_close_alt"] = alt_oc
    json.dump(res, open(f"{a.out}/shop_timing.json", "w"), indent=1, default=float)
    pd.set_option("display.width", 250)
    print(shop.round(3).to_string(index=False))
    print(pv.round(3).to_string(index=False))
    print(by_mk.round(3).to_string(index=False))
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
