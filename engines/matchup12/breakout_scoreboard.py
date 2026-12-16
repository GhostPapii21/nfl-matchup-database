"""Frozen breakout scoreboard: the 31/60 champion vs two challengers, top 10 per week, same breakout definition.

Research only (projection_ready=false, production_weight=0). Configs were frozen on 2026-12-16 before Week 15 kicked
off; FROZEN_HASH below is the sha256 of the SPEC json, and the script refuses to run if SPEC changes.
Weeks 9-14 are retrospective (the champion was picked on them). Weeks 15-18 are the prospective test: each is scored
once its games are final, using only quotes retrieved before kickoff and features built from earlier weeks.

    python -m engines.matchup12.breakout_scoreboard --end 15     # after Week 15 is final (~4 min)

Writes research/breakout_3160_audit_2026-12-16/scoreboard/scoreboard_2026.json and picks_2026.csv.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from datetime import datetime, timezone

import numpy as np
import pandas as pd

from . import data, features as F, model as M, volume_efficiency as V, edge_layer as E, line_history as LH

DIB = ["dib_secondary", "dib_front", "dib_lb_checkdown"]
MK = ["prop_yds_line", "prop_vs_base", "has_prop"]
SPEC = {
    "breakout": "engines/matchup12/usage.py is_breakout (unchanged)", "k": 10, "season": 2026,
    "retrospective_weeks": [9, 14], "prospective_weeks": [15, 18],
    "lines": "engines/matchup12/line_history.last_prekick (quotes_props + git direct_lines + data/prop-captures)",
    "configs": {
        "A_champion_31of60": {"feats": "BASE+VOL+EFF+DIB", "train": "2026 weeks < w"},
        "C_candidate_plus_props_pooled": {"feats": "BASE+VOL+EFF+DIB+MK", "train": "2025 all + 2026 weeks < w"},
        "E_avg_champion_market_pooled": {"feats": "mean logit of A and (BASE+implied_tt+wp_pre+MK, pooled)",
                                         "train": "A in-season; market 2025 all + 2026 weeks < w"},
    },
    "selection_rule": "E was the best 2025 wk9-18 config (42/100) of those tested on 2026-12-16; C is the props "
                      "version of the champion. A challenger replaces A only if it leads on weeks 15-18 by more "
                      "than the noise (binomial SD ~2.2 hits per 20 picks) AND on 2025.",
}
# Rico 2026-12-16: official target and ceiling = 37/60 (the perfect-volume ceiling). Not part of SPEC, so the
# frozen configs keep their hash. Prospective scoring reports the rate against 37/60 = 61.7%.
TARGET = {"hits": 37, "of": 60, "rate": 37 / 60, "set_by": "Rico", "set_utc": "2026-12-16T13:54Z"}
FROZEN_HASH = "bb040af4b846949f117cacba852af846a8f06f49927690ab303848712ed6f737"
OUT = os.path.join(data.REPO, "research/breakout_3160_audit_2026-12-16/scoreboard")


def spec_hash():
    return hashlib.sha256(json.dumps(SPEC, sort_keys=True).encode()).hexdigest()


def _lg(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def frame(season, end, lines=None):
    d = E.add_components(E._features(season, end), season)
    if lines is not None:
        d = E.attach_props(d.drop(columns=["rec_line", "rush_line", "has_prop", "prop_yds_line", "prop_vs_base",
                                           "yds_l7"], errors="ignore"), season, lines=lines)
    return d.drop_duplicates(["week", "player_id"]).reset_index(drop=True)


def score(d26, d25, weeks):
    cols = sorted(set(d25.columns) & set(d26.columns))
    cand = F.BASE + V.VOL + V.EFF + DIB
    mkt = F.BASE + ["implied_tt", "wp_pre"] + MK
    p = lambda f, tr, te: M.predict(M.fit(tr, f), te).p_breakout.values
    rows, picks = [], []
    for w in weeks:
        te = d26[d26.week == w]
        if te.empty or te.breakout.isna().all():
            continue
        tri = d26[d26.week < w]
        trp = pd.concat([d25[cols], tri[cols]])
        s = {"A_champion_31of60": _lg(p(cand, tri, te)),
             "C_candidate_plus_props_pooled": _lg(p(cand + MK, trp, te))}
        s["E_avg_champion_market_pooled"] = (s["A_champion_31of60"] + _lg(p(mkt, trp, te))) / 2
        for k, v in s.items():
            x = te.assign(score=v).sort_values("score", ascending=False).head(SPEC["k"])
            rows.append({"week": int(w), "config": k, "hits": int(x.breakout.sum()),
                         "picks": int(len(x)), "has_prop_share": float(te.has_prop.mean())})
            picks.append(x[["week", "game_id", "team", "opp", "name", "pos", "score", "has_prop", "rec_line",
                            "rush_line", "rec_yds", "rush_yds", "ppr", "breakout"]].assign(config=k))
    return pd.DataFrame(rows), pd.concat(picks)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--end", type=int, required=True, help="last final week of 2026 to score")
    a = ap.parse_args(argv)
    h = spec_hash()
    if h != FROZEN_HASH:
        raise SystemExit(f"SPEC changed (hash {h} != frozen {FROZEN_HASH}); a changed config is a new challenger")
    lines = LH.wide(LH.last_prekick(2026))
    d26 = frame(2026, a.end, lines)
    d25 = frame(2025, 18)
    res, picks = score(d26, d25, range(9, a.end + 1))
    os.makedirs(OUT, exist_ok=True)
    piv = res.pivot(index="week", columns="config", values="hits")
    lo, hi = SPEC["prospective_weeks"]
    summ = {"frozen_hash": h, "scored_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "flags": {"projection_ready": False, "production_weight": 0.0}, "target": TARGET,
            "weekly": {int(w): r.to_dict() for w, r in piv.iterrows()},
            "retrospective_wk9_14": piv.loc[9:14].sum().to_dict(),
            "prospective_wk15_18": piv.loc[lo:hi].sum().to_dict() if piv.index.max() >= lo else {},
            "prospective_picks": int(10 * len(piv.loc[lo:hi])) if piv.index.max() >= lo else 0,
            "has_prop_share": res.groupby("week").has_prop_share.first().round(3).to_dict()}
    json.dump(summ, open(os.path.join(OUT, "scoreboard_2026.json"), "w"), indent=1, default=float)
    picks.to_csv(os.path.join(OUT, "picks_2026.csv"), index=False)
    if summ["prospective_picks"]:
        summ["prospective_rate_vs_target"] = {k: round(v / summ["prospective_picks"], 3) for k, v in
                                              summ["prospective_wk15_18"].items()} | {"target_rate": round(TARGET["rate"], 3)}
        json.dump(summ, open(os.path.join(OUT, "scoreboard_2026.json"), "w"), indent=1, default=float)
    print(json.dumps({k: summ.get(k) for k in ("target", "retrospective_wk9_14", "prospective_wk15_18",
                                               "prospective_picks", "prospective_rate_vs_target")}, indent=1))
    print(piv)


if __name__ == "__main__":
    main()
