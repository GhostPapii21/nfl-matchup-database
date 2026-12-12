"""Grade Rico's logged FanDuel slips: actual results, pregame FanDuel price at his rung, our engine read, TD model.

python -m rico_slips.analyze [--date 20261206] [--refresh]   -> rico_slips/out/legs_graded.csv, summary.json, ANALYSIS.md
"""
from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path

import numpy as np
import pandas as pd

from rico_slips import prices as P
from rico_slips.boxscore import fetch_day, norm_name, player_stats
from rico_slips.common import HERE, action, dec, engine_medians, gap_rel, p_read
from rico_slips.td_model import predict_2026

FAMILY = {"rec_yds": "yardage", "rush_yds": "yardage", "rush_rec_yds": "yardage", "pass_yds": "yardage",
          "receptions": "receptions", "td_anytime": "TD", "td_anytime_either": "TD", "td_2plus": "TD", "td_1h": "TD"}
STAT_COL = {"rec_yds": "rec_yds", "rush_yds": "rush_yds", "rush_rec_yds": "rush_rec_yds", "pass_yds": "pass_yds",
            "receptions": "receptions", "td_anytime": "td", "td_2plus": "td", "td_1h": "td_1h"}


def settle(leg, stats: dict, final: bool):
    """(result, actual). Screenshot voids stay voids; otherwise use the box score once the game is final."""
    if leg.screen_status in ("void_injury", "unseen"):
        return leg.screen_status, None
    if leg.market == "td_anytime_either":
        names = [n.strip() for n in leg.player.split(" or ")]
        tds = [stats.get(norm_name(n), {}).get("td", 0) for n in names]
        actual = sum(tds)
        if not final:
            return ("hit" if actual >= 1 else "pending"), actual
        return ("hit" if actual >= 1 else "miss"), actual
    s = stats.get(norm_name(leg.player))
    if s is None:
        return (leg.screen_status if not final else "no_stats"), None
    actual = s[STAT_COL[leg.market]]
    hit = actual < leg.line if leg.side == "under" else actual >= leg.line
    if final:
        return ("hit" if hit else "miss"), actual
    if leg.side != "under" and hit:
        return "hit", actual
    return "pending", actual


def grade(date: str, refresh: bool, reads_dir: Path) -> pd.DataFrame:
    legs = pd.read_csv(HERE / "data" / "slips_2026-12-06.csv")
    games = fetch_day(date, refresh)
    stats = {g: player_stats(v) for g, v in games.items()}
    final = {g: v.get("_status") == "STATUS_FINAL" for g, v in games.items()}
    td = predict_2026(13)
    td_map = {norm_name(str(r.full_name)): r for r in td.itertuples()}
    snaps, meds = {}, {}
    out = []
    for leg in legs.itertuples():
        gid = f"2026_13_{leg.game}"
        res, actual = settle(leg, stats.get(leg.game, {}), final.get(leg.game, False))
        row = leg._asdict()
        row.pop("Index")
        row.update(result=res, actual=actual, family=FAMILY.get(leg.market, "unknown"))
        if leg.market in ("rec_yds", "rush_yds", "receptions", "rush_rec_yds"):
            if gid not in snaps:
                snap = P.snapshot(gid)
                snaps[gid] = P.player_rows(snap) if snap else pd.DataFrame()
                meds[gid] = engine_medians(reads_dir, gid)
            df = snaps[gid]
            if len(df):
                main = P.fd_main(df, leg.player, leg.market)
                lad = P.fd_ladder(df, leg.player, leg.market)
                rung = leg.line - 0.5 if leg.side == "over" and float(leg.line).is_integer() else leg.line
                at = lad[lad.line == rung]
                m = meds[gid].get((norm_name(leg.player), leg.market))
                g = gap_rel(m, main[0]) if (main and leg.market != "receptions") else None
                rowp = {}
                if main:
                    rowp.update(fd_main_line=main[0], rung_minus_line=round(rung - main[0], 1))
                if m is not None:
                    rowp.update(engine_median=round(m, 1), rung_over_median=round(leg.line / max(m, 0.5), 2))
                rowp["action"] = action(gap_rel(meds[gid].get((norm_name(leg.player), "rec_yds" if leg.market == "receptions" else leg.market)),
                                                (P.fd_main(df, leg.player, "rec_yds") or [None])[0] if leg.market == "receptions" else (main[0] if main else None)))
                if leg.side == "over" and len(at):
                    be_ = float(at.be.iloc[0])
                    rowp.update(fd_pregame_price=float(at.american.iloc[0]), fd_break_even=round(be_, 3))
                    if leg.market != "rush_rec_yds":
                        rowp.update(our_p=round(p_read(be_, g), 3), read_validated=leg.market != "receptions")
                elif leg.side == "under" and main:
                    rowp.update(fd_pregame_price=float(main[2]), fd_break_even=round(P.be(main[2]), 3),
                                our_p=round(1 - p_read(P.be(main[1]), g), 3) if leg.line == main[0] else None)
                row.update(rowp)
        if leg.market.startswith("td"):
            names = [n.strip() for n in leg.player.split(" or ")]
            ps = [td_map.get(norm_name(n)) for n in names]
            if all(ps):
                if leg.market == "td_anytime_either":
                    row["our_p"] = round(1 - np.prod([1 - p.p_anytime for p in ps]), 3)
                else:
                    row["our_p"] = round(float(getattr(ps[0], {"td_anytime": "p_anytime", "td_2plus": "p_2plus", "td_1h": "p_1h"}[leg.market])), 3)
                row["read_validated"] = True
            if leg.leg_odds == leg.leg_odds:
                row.update(fd_pregame_price=None, fd_break_even=round(P.be(leg.leg_odds), 3))
        out.append(row)
    return pd.DataFrame(out)


def summarize(g: pd.DataFrame) -> dict:
    s: dict = {}
    known = g[g.market != "unknown"]
    s["slips"] = int(g.slip_id.nunique())
    s["legs_logged"] = int(len(known))
    slips = g.groupby("slip_id").agg(legs=("slip_legs", "first"), odds=("slip_odds", "first"), stake=("stake", "first"),
                                     status=("slip_status", "first"), returned=("returned", "first"), timing=("timing", "first"),
                                     blocks=("group_id", "nunique"))
    s["slip_table"] = slips.reset_index().to_dict("records")
    s["market_mix"] = Counter(known.market)
    s["family_mix"] = Counter(known.family)
    s["td_share"] = round(float((known.family == "TD").mean()), 3)
    settled = known[known.result.isin(["hit", "miss"])]
    fam = settled.groupby("family").result.apply(lambda x: f"{(x == 'hit').sum()}/{len(x)}")
    s["hit_rate_by_family"] = fam.to_dict()
    s["hit_rate_by_market"] = settled.groupby("market").result.apply(lambda x: f"{(x == 'hit').sum()}/{len(x)}").to_dict()
    # blocks (SGPs / singles)
    blk = []
    for (sid, gid), b in known.groupby(["slip_id", "group_id"]):
        r = b.result
        state = "void" if (r == "void_injury").all() else "miss" if (r == "miss").any() else "pending" if r.isin(["pending", "no_stats"]).any() else "hit"
        blk.append(dict(slip=sid, block=gid, type=b.group_type.iloc[0], legs=len(b), state=state,
                        td_legs=int((b.family == "TD").sum()), killers=list(b[r == "miss"].apply(lambda x: f"{x.player} {x.market} {x.line}", axis=1))))
    s["blocks"] = blk
    sb = pd.DataFrame(blk)
    s["block_hit_rate"] = {t: f"{(x.state == 'hit').sum()}/{x.state.isin(['hit', 'miss']).sum()}" for t, x in sb.groupby(sb.td_legs > 0).__iter__()}
    killers = known[known.result == "miss"]
    s["killer_legs"] = killers[["slip_id", "player", "market", "line", "actual", "our_p", "fd_break_even"]].to_dict("records")
    s["killer_family"] = Counter(killers.family)
    # per-slip: would it be alive without TD legs?
    alive = {}
    for sid, b in known.groupby("slip_id"):
        nontd = b[b.family != "TD"]
        alive[sid] = dict(misses=int((b.result == "miss").sum()), td_misses=int(((b.result == "miss") & (b.family == "TD")).sum()),
                          non_td_misses=int((nontd.result == "miss").sum()))
    s["per_slip_misses"] = alive
    pr = known.dropna(subset=["our_p"]) if "our_p" in known else known.iloc[0:0]
    s["mean_our_p_by_family"] = pr.groupby("family").our_p.mean().round(3).to_dict()
    if "fd_break_even" in known:
        v = known.dropna(subset=["our_p", "fd_break_even"])
        s["value_by_family"] = (v.our_p - v.fd_break_even).groupby(v.family).mean().round(3).to_dict()
    if "rung_over_median" in known:
        s["rung_over_engine_median"] = known.dropna(subset=["rung_over_median"]).groupby("family").rung_over_median.median().to_dict()
        s["rung_minus_fd_line"] = known.dropna(subset=["rung_minus_line"]).groupby("market").rung_minus_line.median().to_dict()
    s["actions_on_his_legs"] = Counter(known.dropna(subset=["action"]).action) if "action" in known else {}
    # same-player stacking & injury exposure
    s["same_player_multi_legs"] = [f"{k[0]}: {k[1]}" for k, v in known.groupby(["slip_id", "player"]).size().items() if v > 1]
    s["injury_voids"] = known[known.result == "void_injury"][["slip_id", "player", "market"]].to_dict("records")
    # implied chance of whole slips (product of our_p, independent) vs payout
    sl = []
    for sid, b in known.groupby("slip_id"):
        b2 = b[b.result != "void_injury"]
        if b2.our_p.notna().all():
            p = float(b2.our_p.prod())
            sl.append(dict(slip=sid, our_chance=round(p, 4), odds=int(b.slip_odds.iloc[0]),
                           ev_per_dollar=round(p * dec(b.slip_odds.iloc[0]) - 1, 2)))
        else:
            sl.append(dict(slip=sid, our_chance=None, unpriced_legs=int(b2.our_p.isna().sum()), odds=int(b.slip_odds.iloc[0])))
    s["slip_chance"] = sl
    return json.loads(json.dumps(s, default=lambda o: dict(o) if isinstance(o, Counter) else str(o)))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--date", default="20261206")
    ap.add_argument("--refresh", action="store_true")
    ap.add_argument("--reads-dir", default=str(HERE / "data" / "reads_w13"))
    ap.add_argument("--out", default=str(HERE / "out"))
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    g = grade(a.date, a.refresh, Path(a.reads_dir))
    g.to_csv(out / "legs_graded.csv", index=False)
    s = summarize(g)
    (out / "summary.json").write_text(json.dumps(s, indent=1))
    print(json.dumps(s, indent=1))
