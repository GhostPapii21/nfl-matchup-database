"""Daily reads + slips for a slate.

  python3 research/parlay_reads_2026-12-05/reads.py --feed-dir <engine_feed dir> --lines-dir pregame/direct_lines \
      --games 2026_13_DET_ATL ... --out <dir>

For every player FanDuel prices (receiving / rushing yards): FanDuel's main line and alt-over ladder, our engine median
(mean of sim_v7 mc and spatial medians, as on the board), the gap, the ACTION, and our read (chance to clear) at every
FanDuel rung. Read = read_model.json fitted on 2026 wk8-12 FanDuel rungs (backtest.py). Actions (actions.py):
  STEP_UP  engine median >= 15% over FanDuel's line: take the line+10 / line+20 alt over (backtest: 27% hit vs 21% priced at +20)
  AGREE    within 15%: FanDuel has it right; every rung lost a little in the backtest, so no leg unless you need one (main line)
  FADE     engine median >= 15% under: no overs (overs at the main line hit 44% vs 52% priced); unders were a coin flip
Slips: cross-game legs are independent; same-game legs use common.joint_prob (measured residual correlations are ~0).
"""
import argparse, json, math, sys
from pathlib import Path
import numpy as np, pandas as pd
sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import ROOT, OUT, dec, be, logit, expit, joint_prob, gap_rel, tag, p_ge   # noqa: E402

MK = {"receiving_yards": "rec_yds", "rushing_yards": "rush_yds", "alt_receiving_yards": "rec_yds", "alt_rushing_yards": "rush_yds"}
RM = json.load(open(OUT / "read_model.json"))
def p_read(be_, g): return float(expit(RM["a"] + RM["b"] * logit(be_) + RM["c"] * g))
def norm(s):
    import unicodedata
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode()
    return " ".join(s.lower().replace("-", " ").replace(".", "").replace("'", "").replace(" jr", "").replace(" sr", "").replace(" iii", "").replace(" ii", "").split())

def engine_p(mkt, t):
    ps = []
    for eng in ("sim_v7_mc", "spatial"):
        e = mkt.get(eng)
        if not e: continue
        q = dict(e.get("q") or {}); q.setdefault("p10", e.get("p10")); q.setdefault("p90", e.get("p90")); q.setdefault("median", e.get("median"))
        q["p50"] = q.get("median")
        p = p_ge(q, t, e.get("ex"))
        if p is not None: ps.append(p)
    return float(np.mean(ps)) if ps else None

def game_reads(gid, feed_dir, lines_dir):
    feed = json.load(open(Path(feed_dir) / f"{gid}.json"))
    L = json.load(open(Path(lines_dir) / f"{gid}.json"))
    byname = {}
    for p in feed["players"]:
        byname[norm(p["player"])] = p
    fd = {}
    for r in L["rows"]:
        if r.get("book") != "fanduel" or r.get("market") not in MK or not r.get("player"): continue
        k = (r["player"], MK[r["market"]])
        d = fd.setdefault(k, {"main": {}, "alt": []})
        if r["market"].startswith("alt_"):
            if r["side"] == "Over": d["alt"].append((float(r["line"]), float(r["american"])))
        else:
            d["main"][r["side"]] = (float(r["line"]), float(r["american"]))
    rows = []
    for (player, mk), d in fd.items():
        if "Over" not in d["main"]: continue
        line, over_price = d["main"]["Over"]
        under_price = d["main"].get("Under", (None, None))[1]
        p = byname.get(norm(player))
        if p is None:   # FanDuel sometimes truncates names ("Amon" for Amon-Ra St. Brown): accept a unique prefix match
            c = [v for k, v in byname.items() if k.startswith(norm(player) + " ") or k.startswith(norm(player))]
            p = c[0] if len(c) == 1 else None
        mkt = (p or {}).get("markets", {}).get(mk) if p else None
        meds = [mkt[e]["median"] for e in ("sim_v7_mc", "spatial") if mkt and mkt.get(e)] if mkt else []
        if not meds:
            rows.append(dict(game_id=gid, player=player, team=None, pos=None, mk=mk, line=line, action="NO_ENGINE", rungs=[])); continue
        med = float(np.mean(meds))
        g = gap_rel(med, line)
        rungs = sorted(set(d["alt"]) | {(line, over_price)})
        rr = []
        for rung, price in rungs:
            rr.append(dict(rung=rung, off=round(rung - line, 1), price=int(price), fanduel_chance=round(be(price), 3),
                           read=round(p_read(be(price), g), 3), engine=None if engine_p(mkt, math.floor(rung) + 1) is None else round(engine_p(mkt, math.floor(rung) + 1), 3),
                           value=round(p_read(be(price), g) * dec(price), 3)))
        rows.append(dict(game_id=gid, player=player, team=p.get("team"), pos=p.get("pos"), player_id=p.get("player_id"), mk=mk,
                         line=line, over_price=int(over_price), under_price=None if under_price is None else int(under_price),
                         engine_median=round(med, 1), engines={e: round(mkt[e]["median"], 1) for e in ("sim_v7_mc", "spatial") if mkt.get(e)},
                         gap=round(g, 3), action=tag(g),
                         backtest_support=("backed (line<=20: 58 player-games, +20 rung 29% vs 18% priced)" if tag(g) == "STEP_UP" and line <= 20
                                           else "NOT backed (lines 20-50 lost; 50+ only 9 cases)" if tag(g) == "STEP_UP"
                                           else "overs lost at every rung" if tag(g) == "FADE" else "FanDuel has it; every rung lost a little"),
                         rungs=rr))
    # FanDuel sometimes lists one player under two spellings (DeMario/Demario Douglas, Brian Thomas / Brian Thomas Jr.): keep the fuller ladder
    best = {}
    for r in rows:
        k = (r.get("player_id") or r["player"], r["mk"])
        if k not in best or len(r["rungs"]) > len(best[k]["rungs"]): best[k] = r
    return list(best.values())

def legs_for(rows):
    """Slip candidates: STEP_UP players' main / line+10 / line+20 overs and their alt-down rungs (anchors)."""
    out = []
    for r in rows:
        if r["action"] != "STEP_UP": continue
        backed = r["line"] <= 20
        for x in r["rungs"]:
            band = ("line-20" if -25 <= x["off"] <= -15 else "line-10" if -15 < x["off"] <= -5 else "main" if x["off"] == 0
                    else "line+10" if 5 <= x["off"] < 15 else "line+20" if 15 <= x["off"] <= 25 else None)
            if band: out.append(dict(game_id=r["game_id"], team=r["team"], player=r["player"], player_id=r["player_id"], mk=r["mk"], band=band, backed=backed, **x))
    return pd.DataFrame(out)

def build_slips(L, k, bands, K=5, same_game=False, min_read=0.0, backed_only=True):
    x = L[L.band.isin(bands) & (L.read >= min_read) & (L.backed | (not backed_only))].sort_values("value", ascending=False)
    slips, used = [], set()
    if same_game:
        import itertools
        for gid, y in x.groupby("game_id"):
            y = y.drop_duplicates("player_id")
            for combo in itertools.combinations(y.head(6).to_dict("records"), k):
                pj = joint_prob(combo, np.array([c["read"] for c in combo])); pay = float(np.prod([dec(c["price"]) for c in combo]))
                slips.append((combo, pj, pay))
        slips = sorted(slips, key=lambda s: -s[1] * s[2])[:K]
    else:
        while len(slips) < K:
            cur, games = [], set()
            for c in x.to_dict("records"):
                if c["player_id"] in used or c["game_id"] in games: continue
                cur.append(c); games.add(c["game_id"]); used.add(c["player_id"])
                if len(cur) == k: break
            if len(cur) < k: break
            slips.append((cur, float(np.prod([c["read"] for c in cur])), float(np.prod([dec(c["price"]) for c in cur]))))
    return [dict(legs=[f'{c["player"]} {"rec" if c["mk"] == "rec_yds" else "rush"} {c["rung"]:g}+ ({c["price"]:+d}, read {c["read"]:.0%})' for c in s],
                 read_hit=round(pj, 3), fanduel_implied=round(float(np.prod([c["fanduel_chance"] for c in s])), 3), payout_decimal=round(pay, 2))
            for s, pj, pay in slips]

def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--feed-dir", required=True); ap.add_argument("--lines-dir", default=str(ROOT / "pregame/direct_lines"))
    ap.add_argument("--games", nargs="+", required=True); ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    rows, lines_meta = [], {}
    for gid in a.games:
        try:
            rows += game_reads(gid, a.feed_dir, a.lines_dir)
            lines_meta[gid] = json.load(open(Path(a.lines_dir) / f"{gid}.json"))["retrieved_utc"]
        except FileNotFoundError as e:
            print("skip", gid, e)
    L = legs_for(rows)
    slips = {}
    if len(L):
        slips = {"step_up_singles_line+20": [dict(legs=[f'{c["player"]} {"rec" if c["mk"] == "rec_yds" else "rush"} {c["rung"]:g}+ ({c["price"]:+d})'],
                                                  read_hit=c["read"], fanduel_implied=c["fanduel_chance"], payout_decimal=round(dec(c["price"]), 2))
                                             for c in L[(L.band == "line+20") & L.backed].sort_values("value", ascending=False).drop_duplicates("player_id").head(10).to_dict("records")],
                 "step_up_2leg_line+10": build_slips(L, 2, ["line+10"]),
                 "step_up_2leg_main": build_slips(L, 2, ["main"]),
                 # as backtested: any rung of any STEP_UP player with read >= .75, best read x payout (17/22 hit, +33%)
                 "anchor_3leg_step_up_players": build_slips(L, 3, ["line-20", "line-10", "main", "line+10", "line+20"], min_read=.75, backed_only=False),
                 "same_game_2leg": build_slips(L, 2, ["main", "line+10", "line-10"], same_game=True)}
    json.dump(dict(read_model=RM, lines_retrieved_utc=lines_meta, players=rows, slips=slips), open(out / "reads.json", "w"), indent=1)
    flat = []
    for r in rows:
        def at(lo, hi):
            c = [x for x in r["rungs"] if lo <= x["off"] <= hi]
            return min(c, key=lambda x: abs(x["off"] - (lo + hi) / 2)) if c else None
        rec = dict(game=r["game_id"][8:], player=r["player"], team=r["team"], stat=r["mk"], fanduel_line=r["line"],
                   engine_median=r.get("engine_median"), gap_pct=None if r.get("gap") is None else round(100 * r["gap"]), action=r["action"],
                   support=r.get("backtest_support"))
        for lab, (lo, hi) in (("line-20", (-25, -15)), ("line-10", (-14.9, -5)), ("main", (0, 0)), ("line+10", (5, 14.9)), ("line+20", (15, 25))):
            x = at(lo, hi)
            rec[f"{lab}_rung"] = None if x is None else x["rung"]; rec[f"{lab}_price"] = None if x is None else x["price"]
            rec[f"{lab}_read"] = None if x is None else x["read"]
        for t in (60, 70, 80, 90, 100):
            x = [y for y in r["rungs"] if y["rung"] == t - 0.5]
            rec[f"{t}+_price"] = x[0]["price"] if x else None; rec[f"{t}+_read"] = x[0]["read"] if x else None
        flat.append(rec)
    pd.DataFrame(flat).sort_values(["game", "action", "gap_pct"], ascending=[True, True, False]).to_csv(out / "reads.csv", index=False)
    print(len(rows), "player-markets;", pd.Series([r["action"] for r in rows]).value_counts().to_dict())
    return rows, slips

if __name__ == "__main__":
    main()
