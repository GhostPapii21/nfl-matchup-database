"""Settled-slip payout and hit-rate tables for the SGP/correlation study (research only, shadow).

Reads frozen copies in research/sgp_correlation/data/inputs/ (copied from the box on the date in inputs/MANIFEST.json).
Ticket pool (NFL, deduped by source window): board tickets Sep25-Oct6, nfl-sim pnl_ledger Oct12-Nov2+, FanDuel screenshot
tickets Nov30, Dec6 screenshots. Leg level: bet-log.csv NFL rows + Dec6 screenshot legs. NBA: GhostPapii21/nba-simulation-model
paper/holdout_recal_1122/tracker.csv (cross-sport structure only). Model-built same-game slips: calibration/outputs slips csv.
Nothing is imputed; unknown odds/legs stay None and are excluded from the stat they would feed (n shown everywhere).
"""
from __future__ import annotations
import csv, json, re, math, statistics as st
from collections import Counter, defaultdict
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent
IN = HERE / "data/inputs"
ROOT = HERE.parents[1]


def rd(p):
    with open(p, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def dec_from(odds):
    """American like '+2849' / '2849' / '-110' or PrizePicks multiplier like '23.5x' -> decimal payout multiple (stake incl.)."""
    if odds is None: return None
    s = str(odds).strip().replace("≈", "")
    if not s or s.lower() in ("n/a", "nan"): return None
    m = re.fullmatch(r"([0-9.]+)x", s)
    if m: return float(m.group(1))
    m = re.match(r"^([+-]?)(\d+)\b", s)
    if not m or "x" in s: return None
    v = float(m.group(2)); sign = -1 if m.group(1) == "-" else 1
    return 1 + v / 100 if sign > 0 else 1 + 100 / v


def norm_result(r, returned=None, stake=None):
    r = (r or "").strip().lower()
    if r.startswith("win") or r in ("won", "cashed") and (returned or 0) and stake and returned > stake * 0.0: return "win"
    if r.startswith("cashed out") or r == "cashed_out": return "cashout"
    if r.startswith("loss") or r == "lost": return "loss"
    return "other"


def bucket(n):
    if n is None: return "unknown"
    return "1" if n == 1 else "2" if n == 2 else "3" if n == 3 else "4" if n == 4 else "5-6" if n <= 6 else "7-9" if n <= 9 else "10-12" if n <= 12 else "13+"


def to_int(x):
    try: return int(float(str(x).split("/")[0]))
    except Exception: return None


def tickets():
    T = []
    for r in rd(IN / "history_board_tickets.csv"):
        if r["sport"] != "NFL": continue
        legs = to_int(r["legs"]); stake = float(r["stake"] or 0); ret = float(r["returned"] or 0)
        T.append(dict(src="board_tickets", date=r["date"], platform=r["platform"], legs=legs, odds=r["odds"], dec=dec_from(r["odds"]), stake=stake, returned=ret,
                      res=("win" if (r["status"] == "won" or (r["status"] == "cashed" and ret > stake)) else "partial" if r["status"] == "cashed" else "cashout" if r["status"] == "cashed_out" else "loss" if r["status"] == "lost" else "other")))
    for r in rd(IN / "pnl_ledger.csv"):
        if "NBA" in r["game"] and "NFL" not in r["game"] and "NE @" not in r["game"]: continue
        legs = to_int(r["legs"]) if re.fullmatch(r"\d+", (r["legs"] or "").strip()) else None
        stake = float(r["stake_cash"] or 0) + (float(r["stake_bonus"]) if re.fullmatch(r"[\d.]+", r["stake_bonus"] or "") else 0)
        res = norm_result(r["result"])
        T.append(dict(src="pnl_ledger", date=r["date"], platform=r["book"], legs=legs, odds=r["odds"], dec=dec_from(r["odds"]), stake=stake, returned=(float(r["stake_cash"]) + float(r["cash_pnl"]) if float(r["stake_cash"] or 0) > 0 and r["cash_pnl"] else None),
                      res=res, cash_pnl=float(r["cash_pnl"] or 0), mixed_sport=("NBA" in r["game"]), bonus_only=(float(r["stake_cash"] or 0) == 0)))
    seen = {(t["date"], t["legs"]) for t in T if t["src"] == "pnl_ledger"}
    for r in rd(IN / "history_tickets.csv"):
        if r["date"] < "2026-11-03": continue  # Oct26-Nov2 tickets are already in pnl_ledger
        legs = to_int(r["legs"]); stake = float(r["stake"] or 0); ret = float(r["returned"] or 0) if r["returned"] else None
        T.append(dict(src="history_tickets", date=r["date"], platform=r["platform"], legs=legs, odds=r["odds"], dec=dec_from(r["odds"]), stake=stake, returned=ret,
                      res=("win" if r["status"] == "won" else "loss" if r["status"] == "lost" else "cashout" if r["status"] == "cashed_out" else "other")))
    for r in rd(IN / "slips_2026-12-06.csv"):
        pass
    seen_slip = {}
    for r in rd(IN / "slips_2026-12-06.csv"):
        seen_slip.setdefault(r["slip_id"], r)
    for sid, r in seen_slip.items():
        res = {"lost": "loss", "won": "win", "cashed_out": "cashout"}.get(r["slip_status"], "other")
        T.append(dict(src="dec6_screens", date="2026-12-06", platform="FD", legs=to_int(r["slip_legs"]), odds=r["slip_odds"], dec=dec_from(r["slip_odds"]), stake=float(r["stake"]) if r["stake"] else None, returned=float(r["returned"]) if r["returned"] else None, res=res, status_raw=r["slip_status"]))
    return T


def ticket_tables(T):
    # settled = win or loss with known leg count and decimal odds
    out = {"pool": {"tickets_all": len(T), "by_source": dict(Counter(t["src"] for t in T)), "by_result": dict(Counter(t["res"] for t in T))}}
    rows = []
    for b in ("1", "2", "3", "4", "5-6", "7-9", "10-12", "13+"):
        g = [t for t in T if bucket(t["legs"]) == b and t["res"] in ("win", "loss")]
        gp = [t for t in g if t["dec"]]
        wins = sum(t["res"] == "win" for t in g)
        decs = [t["dec"] for t in gp]
        exp = sum(1 / d for d in decs)
        rr = [t for t in g if t.get("returned") is not None and t.get("stake") and not t.get("bonus_only")]
        roi = round((sum(t["returned"] for t in rr) - sum(t["stake"] for t in rr)) / sum(t["stake"] for t in rr), 3) if rr else None
        rows.append(dict(legs=b, roi_tickets=len(rr), roi_cash=roi, settled_tickets=len(g), wins=wins, hit_rate=(round(wins / len(g), 4) if g else None),
                         priced_tickets=len(gp), median_decimal=round(st.median(decs), 1) if decs else None, geo_mean_leg_decimal=(round(float(np.exp(np.mean([math.log(t["dec"]) / t["legs"] for t in gp if t["legs"]]))), 3) if gp else None),
                         min_decimal=round(min(decs), 1) if decs else None, max_decimal=round(max(decs), 1) if decs else None,
                         implied_wins_from_price=round(exp, 2) if decs else None, wins_among_priced=sum(t["res"] == "win" for t in gp),
                         note=("n<10: too small to read" if len(g) < 10 else "")))
    out["by_leg_count"] = rows
    allp = [t for t in T if t["res"] in ("win", "loss") and t["dec"]]
    out["all_priced"] = dict(n=len(allp), wins=sum(t["res"] == "win" for t in allp), implied_wins=round(sum(1 / t["dec"] for t in allp), 2), mean_implied_p=round(float(np.mean([1 / t["dec"] for t in allp])), 4))
    rr = [t for t in T if t["res"] in ("win", "loss") and t.get("returned") is not None and t.get("stake") and not t.get("bonus_only")]
    out["cash_roi_overall"] = dict(tickets=len(rr), stake=round(sum(t["stake"] for t in rr), 2), returned=round(sum(t["returned"] for t in rr), 2), roi=round((sum(t["returned"] for t in rr) - sum(t["stake"] for t in rr)) / sum(t["stake"] for t in rr), 3), note="win/loss tickets with known stake and return only; excludes cashouts, partial payouts, bonus-bet stakes")
    bysrc = {}
    for s in sorted({t["src"] for t in T}):
        q = [t for t in rr if t["src"] == s]
        if q: bysrc[s] = dict(tickets=len(q), wins=sum(t["res"] == "win" for t in q), stake=round(sum(t["stake"] for t in q), 2), returned=round(sum(t["returned"] for t in q), 2), roi=round((sum(t["returned"] for t in q) - sum(t["stake"] for t in q)) / sum(t["stake"] for t in q), 3), dates=[min(t["date"] for t in q), max(t["date"] for t in q)])
    out["cash_roi_by_source"] = bysrc
    out["unpriced_or_unknown_legs"] = dict(settled_no_odds=sum(1 for t in T if t["res"] in ("win", "loss") and not t["dec"]), settled_no_legcount=sum(1 for t in T if t["res"] in ("win", "loss") and t["legs"] is None), cashouts=sum(t["res"] == "cashout" for t in T), partial_payouts=sum(t["res"] == "partial" for t in T))
    # money: cash tickets with stake and known cash result
    cash = [t for t in T if t["src"] == "pnl_ledger" and not t.get("bonus_only")]
    out["pnl_ledger_cash"] = dict(n=len(cash), cash_pnl_sum=round(sum(t["cash_pnl"] for t in cash), 2), stake_sum=round(sum(t["stake"] for t in cash), 2))
    return out


def leg_level():
    rows = [r for r in rd(IN / "bet-log.csv") if r["sport"] == "NFL"]
    by = defaultdict(list)
    for r in rows: by[r["bet_id"]].append(r)
    legs_hm = Counter(); cat = defaultdict(Counter)
    def cat_of(p):
        p = p.lower()
        if "anytime td" in p or "td" in p and "pass" not in p: return "td"
        if "rush" in p and "rec" in p: return "rush_rec_yds"
        if "rec" in p and "yds" in p: return "rec_yds"
        if "receptions" in p or "rec " in p or p.endswith("rec"): return "receptions"
        if "rush" in p and "rec" in p: return "rush_rec_yds"
        if "rush" in p: return "rush_yds"
        if "pass" in p: return "pass"
        if "spread" in p or "moneyline" in p or "total" in p or "team" in p: return "game_side_total"
        return "other"
    for r in rows:
        if r["result"] in ("hit", "miss"):
            legs_hm[r["result"]] += 1; cat[cat_of(r["prop"])][r["result"]] += 1
    tk = []
    for b, L in by.items():
        res = Counter(l["result"] for l in L)
        hits, miss = res["hit"], res["miss"]
        unk = len(L) - hits - miss
        st_ = L[0]["ticket_status"].lower()
        tk.append(dict(id=b, n=len(L), hits=hits, miss=miss, unknown=unk, lost=st_.startswith("loss"), won=st_.startswith("win")))
    full = [t for t in tk if t["unknown"] == 0 and (t["lost"] or t["won"])]
    out = {"nfl_leg_rows": len(rows), "nfl_tickets": len(by), "legs_hit": legs_hm["hit"], "legs_miss": legs_hm["miss"],
           "leg_hit_rate": round(legs_hm["hit"] / max(1, legs_hm["hit"] + legs_hm["miss"]), 4),
           "by_category": {k: dict(hit=v["hit"], miss=v["miss"], n=v["hit"] + v["miss"], rate=round(v["hit"] / (v["hit"] + v["miss"]), 3)) for k, v in sorted(cat.items()) if v["hit"] + v["miss"] >= 1},
           "fully_graded_tickets": len(full)}
    p = out["leg_hit_rate"]
    byn = defaultdict(list)
    for t in full: byn[bucket(t["n"])].append(t)
    tab = []
    for b, L in byn.items():
        ns = [t["n"] for t in L]; frac = [t["hits"] / t["n"] for t in L]
        miss_dist = Counter(min(t["miss"], 4) for t in L)
        exp_all = float(np.mean([p ** t["n"] for t in L]))
        tab.append(dict(legs=b, tickets=len(L), won=sum(t["won"] for t in L), mean_frac_legs_hit=round(float(np.mean(frac)), 3), exactly_one_miss=miss_dist[1], two_misses=miss_dist[2], three_plus=miss_dist[3] + miss_dist[4],
                        independent_expected_hit_rate_at_pooled_leg_rate=round(exp_all, 4), independent_expected_wins=round(exp_all * len(L), 2)))
    out["by_ticket_size_fully_graded"] = sorted(tab, key=lambda x: ["1", "2", "3", "4", "5-6", "7-9", "10-12", "13+"].index(x["legs"]))
    return out


def model_slips():
    rows = rd(ROOT / "calibration/outputs/slip_joint_validation_wk04_09_n2000_slips.csv")
    out = {"n_rows": len(rows)}
    fam = defaultdict(list)
    for r in rows:
        try: legs = len(json.loads(r["legs"]))
        except Exception: legs = None
        if r["hit"] in ("0", "1", "0.0", "1.0"):
            fam[(r["family"], legs)].append((float(r["p_joint"]), float(r["p_indep"]), int(float(r["hit"]))))
    tab = []
    for (f, n), v in sorted(fam.items(), key=lambda x: (x[0][1] or 0, x[0][0])):
        a = np.array(v)
        tab.append(dict(family=f, legs=n, n=len(v), hit_rate=round(float(a[:, 2].mean()), 4), mean_p_joint=round(float(a[:, 0].mean()), 4), mean_p_indep=round(float(a[:, 1].mean()), 4),
                        brier_joint=round(float(((a[:, 0] - a[:, 2]) ** 2).mean()), 4), brier_indep=round(float(((a[:, 1] - a[:, 2]) ** 2).mean()), 4)))
    out["by_family_and_leg_count"] = tab
    for n in (2, 3):
        v = np.array([x for (f, k), vv in fam.items() if k == n for x in vv])
        if len(v): out[f"all_{n}_leg"] = dict(n=len(v), hit_rate=round(float(v[:, 2].mean()), 4), mean_p_joint=round(float(v[:, 0].mean()), 4), mean_p_indep=round(float(v[:, 1].mean()), 4))
    return out


def nba():
    rows = rd(IN / "nba_tracker.csv")
    out = defaultdict(lambda: dict(n=0, win=0, dec=[], be=[]))
    for r in rows:
        if r["result"] not in ("win", "loss"): continue
        n = int(r["n_legs"]); k = (r["kind"], "SGP(1 game)" if len(set(r["games"].split(";"))) == 1 else "multi-game")
        for key in ((k[0], n), ("all", n), (k[1], n)):
            o = out[key]; o["n"] += 1; o["win"] += r["result"] == "win"; o["dec"].append(float(r["slip_decimal"])); o["be"].append(float(r["real_price_be"]))
    tab = [dict(group=str(k[0]), legs=k[1], n=v["n"], wins=v["win"], hit_rate=round(v["win"] / v["n"], 3), mean_decimal=round(float(np.mean(v["dec"])), 3), mean_real_price_breakeven=round(float(np.mean(v["be"])), 4), note="NBA, cross-sport structure only") for k, v in sorted(out.items(), key=lambda x: (str(x[0][0]), x[0][1]))]
    return {"rows": len(rows), "settled": sum(1 for r in rows if r["result"] in ("win", "loss")), "table": tab}


def fair_hold():
    """Arithmetic only: n-leg parlay of -110 legs vs 2^n fair; and a flat 4.55% vig per leg with true p=.5."""
    t = []
    for n in range(1, 9):
        mult = (1 + 100 / 110) ** n; t.append(dict(legs=n, payout_multiple=round(mult, 3), american=round((mult - 1) * 100), hold_if_each_leg_is_50pct=round(1 - mult / 2 ** n, 4), break_even_hit_rate=round(1 / mult, 4)))
    return t


def main():
    T = tickets()
    out = dict(meta=dict(note=__doc__.strip().split("\n")[0], inputs=json.load(open(IN / "MANIFEST.json"))),
               nfl_tickets=ticket_tables(T), nfl_legs=leg_level(), model_built_same_game_slips_wk4_9_BACKTEST=model_slips(), nba=nba(), arithmetic_hold_at_minus110=fair_hold())
    (HERE / "data/slip_history.json").write_text(json.dumps(out, indent=1, default=str))
    print(json.dumps(out["nfl_tickets"], indent=1)); print(json.dumps(out["nfl_legs"], indent=1)); print(json.dumps(out["model_built_same_game_slips_wk4_9_BACKTEST"], indent=1)[:2500]); print(json.dumps(out["nba"], indent=1)[:3000])

if __name__ == "__main__":
    main()
