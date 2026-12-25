"""Does the champion beat Polymarket's closing prices on player props, 2026?

    python -m research.polymarket_close.test forecasts      # champion's walk-forward ranges for 2026, saved one stat at a time
    python -m research.polymarket_close.test                # score them against the closing prices

Rules, fixed on 2026-12-25 before any result was seen:
  data    every rung priced 10 to 90 cents in the last 20 minutes before kickoff: passing, rushing, receiving and combined yards, receptions
  ours    the champion's range, each week forecast from earlier weeks only, then `fit_chance` learned on earlier weeks only (900 rows or more)
  market  halfway between what Yes costs and what No pays
  pick    for each player and market, the one rung and side with the best expected return, if it is 2% or more after the ask price and the fee
  score   return per dollar with a 95% range that treats a game as one unit, and squared error against the market
Profit is claimed only if the whole 95% range is above zero. These 2026 weeks were looked at many times while the model was built, and the
champion was given the sportsbooks' closing line, so a good number here is a lead to be confirmed on frozen forecasts, not proof.
"""
import glob
import json
import re
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from engines.intelligence import brain as B, history as H, learner as M, line_results as L

ROOT = Path(__file__).resolve().parents[2]
CACHE = ROOT / "pregame" / ".cache" / "polymarket_close"
MARKET = {"passing_yards": "pass_yds", "rushing_yards": "rush_yds", "receiving_yards": "rec_yds", "rush_rec_yards": "rush_rec_yds", "receptions": "receptions"}
_X = None


def norm(n):
    return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv|v)\b\.?", "", str(n).lower()))


def _one(m):
    cfg = json.loads((ROOT / B.STORE / "state.json").read_text())["champion"]["settings"]
    z = _X[_X.market == m]
    M.walk(z, cfg, [b for b in M.blocks(_X) if min(b) > 202600]).to_parquet(CACHE / f"{m}.parquet")
    print(m, "saved", flush=True)


def forecasts():
    global _X
    hist, snap = H.load(ROOT), M.snaps(ROOT)
    res = pd.read_csv(ROOT / L.STORE / "results.csv.gz", low_memory=False)
    _X = M.frame(hist, snap, res[[*M.KEY, "line", "fair_over"]].drop_duplicates(M.KEY))
    CACHE.mkdir(parents=True, exist_ok=True)
    with ProcessPoolExecutor(3) as ex:
        list(ex.map(_one, [m for m in MARKET.values() if not (CACHE / f"{m}.parquet").exists()]))


def prices():
    p = pd.concat([pd.read_csv(f) for f in glob.glob(str(ROOT / "data/lines/polymarket/2026_*/close.csv.gz"))], ignore_index=True)
    p = p[p.market.isin(MARKET) & p.yes.between(.10, .90) & p.no.between(.10, .92)]
    return p.assign(market=p.market.map(MARKET), who=p.player.map(norm), fair=(p.yes + 1 - p.no) / 2)


def joined():
    f = pd.concat([pd.read_parquet(CACHE / f"{m}.parquet") for m in MARKET.values()], ignore_index=True)
    r = pd.read_parquet(ROOT / json.loads((ROOT / "engines/current_inputs.json").read_text())["inputs"]["roster_2026"]["path"], columns=["gsis_id", "full_name"])
    f["who"] = f.player_id.map(r.dropna().drop_duplicates("gsis_id").set_index("gsis_id").full_name).map(norm)
    p = prices()
    d = p.merge(f, on=["game_id", "market", "who"])
    q = d[M.QC].to_numpy(float)
    d["p_raw"] = np.clip((q > d.line.to_numpy(float)[:, None]).mean(1), .01, .99)
    d["won_yes"] = d.actual > d.line
    d["fair_over"], d["result_ou"] = d.fair, np.where(d.won_yes, "OVER", "UNDER")
    print(f"{len(p)} prices, {len(d)} matched to a forecast, {d.game_id.nunique()} games; our result agrees with theirs on {np.mean(d.won_yes == (d.result == 'yes')):.1%}")
    return d.drop(columns=["result", *M.QC]).rename(columns={"result_ou": "result"})


def score(d):
    out = []
    for k, z in d.groupby("k"):
        old = d[d.k < k]
        if len(old) >= 900:
            out.append(z.assign(p=M.chance(M.fit_chance(old), z.fair_over, z.p_raw)))
    d = pd.concat(out, ignore_index=True)
    y = d.won_yes * 1.0
    cost = lambda a: a + d.fee * a * (1 - a)
    cy, cn = cost(d.yes), cost(d.no)
    ey, en = d.p / cy - 1, (1 - d.p) / cn - 1
    d["side"], d["ev"], d["cost"] = np.where(ey >= en, "yes", "no"), np.maximum(ey, en), np.where(ey >= en, cy, cn)
    d["won"] = np.where(d.side == "yes", d.won_yes, ~d.won_yes)
    d["said"], d["ret"] = np.where(d.side == "yes", d.p, 1 - d.p), np.where(d.won, 1 / d.cost - 1, -1.0)
    best = d.sort_values("ev").drop_duplicates(M.KEY, keep="last")
    pick = best[best.ev >= .02]
    row = lambda z: {"picks": len(z), "games": z.game_id.nunique(), "said": round(z.said.mean(), 3), "hit": round(z.won.mean(), 3), "cost": round(z.cost.mean(), 3), "return": B.interval(z.ret, z.game_id)} if len(z) > 20 else {"picks": len(z)}
    return {"weeks": f"{d.k.min()} to {d.k.max()}", "prices": len(d), "games": d.game_id.nunique(), "ours_minus_market_squared_error": B.interval((d.p - y) ** 2 - (d.fair - y) ** 2, d.game_id),
            "raw_minus_market_squared_error": B.interval((d.p_raw - y) ** 2 - (d.fair - y) ** 2, d.game_id), "market_calibration": [{"price": str(b), "n": len(z), "fair": round(z.fair.mean(), 3), "happened": round(z.won_yes.mean(), 3)} for b, z in d.groupby(pd.cut(d.fair, [0, .2, .35, .5, .65, .8, 1]), observed=True)],
            "picks": row(pick), "by_market": {m: row(z) for m, z in pick.groupby("market")}, "by_side": {m: row(z) for m, z in pick.groupby("side")},
            "by_expected_return": {str(b): row(z) for b, z in pick.groupby(pd.cut(pick.ev, [.02, .05, .1, .2, 9], include_lowest=True), observed=True)}}


if __name__ == "__main__":
    if sys.argv[1:] == ["forecasts"]:
        forecasts()
    else:
        r = score(joined())
        Path(__file__).with_name("results.json").write_text(json.dumps(r, indent=1, default=float) + "\n")
        print(json.dumps(r, indent=1, default=float))
