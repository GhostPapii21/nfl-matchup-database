"""Do breakout triggers pay at FanDuel's alt-ladder rung? 2026 wk6-13 only (all held out from the 2024 dev season).

python research/breakout_triggers_2026-12-07/rungs.py --data /tmp/bt --out /tmp/bt/out

For each main-line row, the rung is FanDuel's alt over (last pre-kick snapshot) nearest the breakout threshold
max(1.5 x line, line + 15) for yards; line + 3 for receptions. We grade whether the player cleared that rung and the
flat-stake ROI at its price, for rows where each trigger fired versus all rows.
"""
from __future__ import annotations

import argparse
import sys

import numpy as np
import pandas as pd

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from triggers import TRIGGERS, boot_ci, payout  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="/tmp/bt")
    ap.add_argument("--out", default="/tmp/bt/out")
    a = ap.parse_args()
    r = pd.read_parquet(f"{a.out}/rows_prepped.parquet")
    r = r[r.season == 2026]
    q = pd.read_csv(f"{a.data}/quotes_props.csv.gz")
    q = q[(q.book == "fanduel") & q.alt & q.pregame & (q.selection == "over")]
    q = q[pd.to_datetime(q.snapshot_utc, utc=True) < pd.to_datetime(q.kickoff_utc, utc=True)]
    q = q.sort_values("snapshot_utc").groupby(["game_id", "market", "player", "line"]).tail(1)
    lad = {k: d[["line", "american"]].values for k, d in q.groupby(["game_id", "market", "player"])}
    rows = []
    for x in r.itertuples():
        L = lad.get((x.game_id, x.market, x.player))
        if L is None:
            continue
        thr = x.line + 3 if x.market == "player_receptions" else max(1.5 * x.line, x.line + 15)
        i = np.argmin(np.abs(L[:, 0] - thr))
        rung, am = L[i]
        if abs(rung - thr) > max(5, .15 * thr):
            continue
        hit = x.actual >= np.ceil(rung)
        rows.append({"idx": x.Index, "rung": rung, "am": am, "p_imp": 100 / (am + 100) if am > 0 else -am / (-am + 100),
                     "hit": int(hit), "ret": payout(np.array([am]))[0] if hit else -1.0})
    g = pd.DataFrame(rows).set_index("idx")
    d = r.drop(columns=["ret"]).join(g, how="inner")
    out = []
    for market in ["player_receiving_yards", "player_rushing_yards", "player_receptions"]:
        m = d[d.market == market]
        lo, hi = boot_ci(m.ret)
        out.append({"trigger": "ALL", "market": market, "n": len(m), "price_implied": m.p_imp.mean(), "hit": m.hit.mean(),
                    "roi": m.ret.mean(), "roi_lo": lo, "roi_hi": hi})
        for name, (rule, mk) in TRIGGERS.items():
            if mk and market not in mk:
                continue
            f = m[rule(m).fillna(False).astype(bool)]
            if len(f) < 15:
                continue
            lo, hi = boot_ci(f.ret)
            out.append({"trigger": name, "market": market, "n": len(f), "price_implied": f.p_imp.mean(), "hit": f.hit.mean(),
                        "roi": f.ret.mean(), "roi_lo": lo, "roi_hi": hi})
    t = pd.DataFrame(out)
    t.to_csv(f"{a.out}/rung_table.csv", index=False)
    pd.set_option("display.width", 200)
    print(t.round(3).to_string())


if __name__ == "__main__":
    main()
