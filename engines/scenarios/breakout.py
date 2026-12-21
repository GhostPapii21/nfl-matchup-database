"""V5.1 vs the 31/60 breakout champion: same breakout definition, same top-10-per-week count.

Per player-week, P(breakout) is read straight from the DOOE trials (scenario-weighted, tilted to the timestamped
line quoted >= 90 min before kickoff when one exists): each trial gives that player's rec, rec yds, rush yds and TDs,
so the breakout rule (engines/matchup12/usage.is_breakout) is applied inside every simulated game.

Configs (rule fixed before scoring 2026: the best 2025 wk9-18 count is the challenger; it must then beat 31/60):
  V      V5.1 probability alone
  A      the 31/60 champion (BASE+VOL+EFF+DIB, refit on 2026 weeks < w)
  A+V    champion features + logit(V5.1) as one more feature (same walk-forward fit; weeks before the trial
         store starts carry no V5.1 value, which handicaps this config)
  avgAV  mean logit of A and V

Needs the matchup12 package from the breakout branch (PR #334, claude/project-thread-fmmlrr) on sys.path, a trial
store built with ``trials run --data-through 14`` (keeps receptions and TDs), and full git history for the lines.

    PYTHONPATH=<worktree of claude/project-thread-fmmlrr> python -m engines.scenarios.breakout \
        --trials runs/scenarios_bo --out research/ghost6_v51/breakout_v51.json
"""
from __future__ import annotations

import argparse
import glob
import json
import os

import numpy as np
import pandas as pd

from . import scenarios as S


def _is_breakout(pos, rec_yds, rush_yds, tds, ppr):
    scrim = rec_yds + rush_yds
    rb = ((scrim > 130) & (tds >= 1)) | (ppr > 22)
    rec = (rec_yds > 110) | (ppr > 22)
    return np.where(pos == "RB", rb, rec)


def v51_probs(trials_dir: str, positions: dict, lead_min=90) -> pd.DataFrame:
    """One row per (game, player): P(breakout) under raw and line-tilted trial weights."""
    from .market import line_as_of, quotes
    rows = []
    for f in sorted(glob.glob(os.path.join(trials_dir, "*.json"))):
        if os.path.basename(f).startswith("manifest"):
            continue
        meta = json.load(open(f))
        z = np.load(f.replace(".json", ".npz"))
        if "dooe_h_p_rec" not in z:
            raise SystemExit(f"{f}: trial store lacks receptions/TDs; rebuild with --data-through 14")
        mh = z["dooe_h_points"] - z["dooe_a_points"]
        tot = z["dooe_h_points"] + z["dooe_a_points"]
        w, src = None, "none"
        ko = quotes().loc[quotes().game_id == meta["game_id"], "ko"] if meta["season"] == 2026 else []
        if len(ko):
            ml = line_as_of(meta["game_id"], ko.iloc[0] - pd.Timedelta(minutes=lead_min))
            if ml:
                w, info = S.market_tilt(mh, tot, ml["home_margin"], ml["total"])
                src = ml["book"] if info.get("ok") else "none"
                w = w if info.get("ok") else None
        if w is None and meta.get("spread_line_home") is not None and meta["season"] == 2025:
            # 2025 has no timestamped game lines in the odds history: nflverse near-close (benchmark only)
            w, info = S.market_tilt(mh, tot, meta["spread_line_home"], meta["total_line"])
            src = "nflverse_close" if info.get("ok") else "none"
            w = w if info.get("ok") else None
        for side in ("h", "a"):
            team = meta["home"] if side == "h" else meta["away"]
            recv = meta["players"][side][:-1]
            rush = meta["rushers"][side][:-1]
            n = len(mh)
            for pid in sorted(set(recv) | set(rush)):
                pos = positions.get(pid)
                if pos not in ("WR", "TE", "RB"):
                    continue
                rec = ry = yr = td = np.zeros(n)
                if pid in recv:
                    i = recv.index(pid)
                    rec = z[f"dooe_{side}_p_rec"][:, i].astype(float)
                    ry = z[f"dooe_{side}_p_rec_yds"][:, i].astype(float)
                    td = z[f"dooe_{side}_p_rec_td"][:, i].astype(float)
                if pid in rush:
                    j = rush.index(pid)
                    yr = z[f"dooe_{side}_p_rush_yds"][:, j].astype(float)
                    td = td + z[f"dooe_{side}_p_rush_td"][:, j].astype(float)
                ppr = rec + 0.1 * (ry + yr) + 6 * td
                b = _is_breakout(pos, ry, yr, td, ppr).astype(float)
                rows.append(dict(game_id=meta["game_id"], season=meta["season"], week=meta["week"], team=team,
                                 player_id=pid, pos=pos, p_v51_raw=float(b.mean()),
                                 p_v51=float(np.average(b, weights=w)) if w is not None else float(b.mean()),
                                 tilt_src=src))
    return pd.DataFrame(rows)


def _lg(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6)
    return np.log(p / (1 - p))


def score(d, d25, weeks, season):
    from engines.matchup12 import features as F, model as M, volume_efficiency as V
    from engines.matchup12.breakout_scoreboard import DIB
    cand = F.BASE + V.VOL + V.EFF + DIB
    p = lambda f, tr, te: M.predict(M.fit(tr, f), te).p_breakout.values  # noqa: E731
    rows, picks = [], []
    for w in weeks:
        te = d[d.week == w]
        if te.empty or te.breakout.isna().all():
            continue
        tri = d[d.week < w]
        s = {"V": _lg(te.p_v51.fillna(1e-4)), "A": _lg(p(cand, tri, te))}
        s["A+V"] = _lg(p(cand + ["lg_v51"], tri, te))
        s["avgAV"] = (s["A"] + s["V"]) / 2
        for k, v in s.items():
            x = te.assign(score=v).sort_values("score", ascending=False).head(10)
            rows.append(dict(season=season, week=int(w), config=k, hits=int(x.breakout.sum())))
            picks.append(x[["week", "player_id", "name", "pos", "team", "breakout"]].assign(config=k, season=season))
    return pd.DataFrame(rows), pd.concat(picks)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--trials", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--frames", nargs=2, metavar=("D26_PKL", "D25_PKL"),
                    help="cached breakout_scoreboard.frame outputs (the line-history walk takes ~10 min)")
    a = ap.parse_args(argv)
    if a.frames:
        d26, d25 = pd.read_pickle(a.frames[0]), pd.read_pickle(a.frames[1])
    else:
        from engines.matchup12 import line_history as LH
        from engines.matchup12.breakout_scoreboard import frame
        d26 = frame(2026, 14, LH.wide(LH.last_prekick(2026)))
        d25 = frame(2025, 18)
    pos = {**dict(zip(d25.player_id, d25.pos)), **dict(zip(d26.player_id, d26.pos))}
    v = v51_probs(a.trials, pos)
    res, picks, cover = [], [], {}
    for season, d, weeks in ((2025, d25, range(9, 19)), (2026, d26, range(9, 15))):
        vv = v[v.season == season][["week", "player_id", "p_v51", "p_v51_raw", "tilt_src"]]
        dd = d.merge(vv, on=["week", "player_id"], how="left")
        sc = dd[dd.week.isin(list(weeks))]
        cover[season] = dict(scored_rows=int(len(sc)), with_v51=int(sc.p_v51.notna().sum()),
                             breakouts=int(sc.breakout.sum()),
                             breakouts_with_v51=int(sc.loc[sc.p_v51.notna(), "breakout"].sum()),
                             tilt_sources=vv.tilt_src.value_counts().to_dict())
        dd["lg_v51"] = _lg(dd.p_v51.fillna(1e-4))
        r, pk = score(dd, d25, weeks, season)
        res.append(r)
        picks.append(pk)
    res = pd.concat(res)
    piv = res.pivot_table(index=["season", "week"], columns="config", values="hits")
    tot = res.groupby(["season", "config"]).hits.sum().unstack()
    best25 = tot.loc[2025].drop("A").idxmax()
    out = dict(coverage=cover, totals={int(s): r.to_dict() for s, r in tot.iterrows()},
               weekly={f"{s}_{w}": r.to_dict() for (s, w), r in piv.iterrows()},
               rule="challenger = best 2025 wk9-18 config other than A; it must beat A's 31/60 on 2026 wk9-14",
               challenger=best25, challenger_2026=int(tot.loc[2026, best25]), champion_2026=int(tot.loc[2026, "A"]),
               flags=dict(projection_ready=False, production_weight=0.0))
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(out, open(a.out, "w"), indent=1, default=int)
    pd.concat(picks).to_csv(a.out.replace(".json", "_picks.csv"), index=False)
    print(json.dumps(out, indent=1, default=int))


if __name__ == "__main__":
    main()
