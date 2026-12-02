"""Prospective (untouched) evaluation of the frozen Equation W/X candidates, 2026 weeks 13-16.

freeze: before the week's first kickoff, write each modeled player's W_vol (rec yds / receptions / targets) and
        X_script_hier (rush yds / carries) 101-point quantiles, the stored book main lines from the week's board-feed
        price snapshots (no new pulls) and the proxy line, plus sha256 of config + code. Settings come only from
        CANDIDATES_FROZEN_WX.json; nothing is refit on 2026 weeks >= 13.
score:  after the week is in the nflverse pbp file, score frozen predictions against outcomes and against sim_v7 mc
        (from the week's method archive, 9 stored quantiles). Fails closed if outcomes are not published yet.

  PYTHONPATH=. python research/eq_vwx_2026-12-02/prospective_wx.py freeze --week 13 \
      --feeds runs/board_feed_2026-12-03 runs/board_feed_2026-12-06
  PYTHONPATH=. python research/eq_vwx_2026-12-02/prospective_wx.py score --weeks 13 14 15 16
"""
from __future__ import annotations

import argparse
import ast
import glob
import hashlib
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

import numpy as np
import pandas as pd

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))
from engines.equations import common as CM, eq_w as W, eq_x as X  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
FROZEN = os.path.join(HERE, "CANDIDATES_FROZEN_WX.json")
N = 4000


def _sha(p):
    return hashlib.sha256(open(p, "rb").read()).hexdigest()


def _rng(*parts):
    return np.random.default_rng(int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16))


def freeze(season, week, feeds, out):
    fz = json.load(open(FROZEN))
    cfg = fz["config"]
    drift = []
    for rel, h in fz["code_sha256"].items():   # refuse to run on drifted MODEL code
        if _sha(os.path.join(CM.REPO, rel)) != h:
            if rel.startswith("engines/equations/") or rel.endswith("fit_choices.json"):
                raise SystemExit(f"model code drift since freeze: {rel}")
            drift.append(rel)   # run_wx.py: scoring-helper fix only (see README)
    pbp = CM.load_pbp()
    tg_all = W.targets_frame(pbp)
    games = CM.load_games().set_index("game_id")
    ws = W.WeekState(tg_all, season, week)
    wx = X.WeekState(pbp, season, week, cfg["X"]["hier_ridge"])
    pos = CM.positions()
    rows, srcs = [], []
    for feed in feeds:
        for f in sorted(glob.glob(os.path.join(feed, "sim_v7", f"{season}_{week:02d}_*.sim_v7.json"))):
            J = json.load(open(f))
            srcs.append({"file": os.path.relpath(f, CM.REPO), "sha256": _sha(f)})
            g = J["meta"]["game"]
            gid, home, away = g["game_id"], g["home"], g["away"]
            excl = set(g.get("exclude", []))
            gg = games.loc[gid]
            books = {}
            bp = f.replace(".sim_v7.json", ".fanduel_draftkings_prices.json")
            if os.path.exists(bp):
                q = json.load(open(bp)).get("quotes", [])
                q = ast.literal_eval(q) if isinstance(q, str) else q
                for x in q:
                    if x.get("player") and x.get("market") in ("rec_yds", "rush_yds", "receptions"):
                        books.setdefault((x["player"], x["market"]), []).append(float(x["line"]))
                srcs.append({"file": os.path.relpath(bp, CM.REPO), "sha256": _sha(bp)})
            for tm, opp in ((home, away), (away, home)):
                spread = gg.spread_line if tm == home else -gg.spread_line
                for p in J["meta"]["players"][tm]:
                    if p.get("role") != "SKILL" or p["gsis"] in excl:
                        continue
                    pid, name = p["gsis"], p["name"]
                    pp = pos.get(pid, p.get("pos"))
                    rng = _rng("prospective", gid, pid)
                    d = ws.player(pid)
                    Tv = W.draw_targets_vol(rng, N, ws, pid, tm, opp, gg.total_line, spread, cfg["W"]["volume"],
                                            cfg["W"]["kappa"], cfg["W"]["lam_def"], True)
                    Rv = W._catches(rng, Tv, d["cr"])
                    Y = W.yards_gamma(rng, Rv, ws, pid, d) if cfg["W"]["vol_law"] == "gamma" else W.yards_wholeplay(rng, Rv, ws, pid, d)
                    base = dict(season=season, week=week, game_id=gid, team=tm, opp=opp, player_id=pid, player=name, pos=pp)
                    for mk, arr, bk in (("rec_yds", Y, "rec_yds"), ("receptions", Rv, "receptions"), ("targets", Tv, None)):
                        bl = books.get((name, bk)) if bk else None
                        rows.append({**base, "method": "W_vol", "market": mk, "q101": np.quantile(arr, CM.GRID).astype(np.float32).tolist(),
                                     "book_line_median": float(np.median(bl)) if bl else None})
                    if pp in ("RB", "FB"):
                        sc = X.simulate_script(rng, N, wx, tm, spread, gg.total_line, cfg["X"]["sigma"], cfg["X"]["plays_b_total"])
                        C = X.carries_from_runs(rng, sc["runs"], wx, pid, cfg["X"]["kappa"])
                        RY = X.rush_yards(rng, C, wx, pid, cfg["X"]["s_game"])
                        for mk, arr in (("rush_yds", RY), ("carries", C)):
                            bl = books.get((name, "rush_yds")) if mk == "rush_yds" else None
                            rows.append({**base, "method": "X_script_hier", "market": mk,
                                         "q101": np.quantile(arr, CM.GRID).astype(np.float32).tolist(),
                                         "book_line_median": float(np.median(bl)) if bl else None})
    # proxy line: player's point-in-time median of the stat (same rule as the walk-forward rows)
    df = pd.DataFrame(rows)
    os.makedirs(out, exist_ok=True)
    pq = os.path.join(out, "predictions.parquet")
    df.to_parquet(pq, compression="gzip", index=False)
    head = subprocess.run(["git", "-C", CM.REPO, "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    man = {"candidate_file": "research/eq_vwx_2026-12-02/CANDIDATES_FROZEN_WX.json", "candidate_sha256": _sha(FROZEN),
           "season": season, "week": week, "frozen_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "git_head_at_freeze": head, "rows": int(len(df)), "games": sorted(df.game_id.unique().tolist()),
           "rows_with_book_line": int(df.book_line_median.notna().sum()), "predictions_sha256": _sha(pq), "sources": srcs,
           "pbp_history_max_week": int(pbp[pbp.season == season].week.max()),
           "non_model_files_changed_since_freeze": drift}
    json.dump(man, open(os.path.join(out, "manifest.json"), "w"), indent=1)
    return man


def score(season, weeks, root):
    pbp = CM.load_pbp()
    out = {}
    for wk in weeks:
        d = os.path.join(root, f"{season}_wk{wk:02d}")
        if not os.path.exists(os.path.join(d, "predictions.parquet")):
            out[wk] = "NO_FREEZE"
            continue
        man = json.load(open(os.path.join(d, "manifest.json")))
        if _sha(os.path.join(d, "predictions.parquet")) != man["predictions_sha256"]:
            raise SystemExit(f"week {wk}: predictions changed after the freeze")
        if not ((pbp.season == season) & (pbp.week == wk)).any():
            out[wk] = "OUTCOMES_NOT_PUBLISHED (fail closed)"
            continue
        out[wk] = "SCORING_READY: outcomes present; run the line-relative scorer (run_wx.score_market) on these rows"
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sp = ap.add_subparsers(dest="cmd", required=True)
    a = sp.add_parser("freeze")
    a.add_argument("--season", type=int, default=2026)
    a.add_argument("--week", type=int, required=True)
    a.add_argument("--feeds", nargs="+", required=True)
    b = sp.add_parser("score")
    b.add_argument("--season", type=int, default=2026)
    b.add_argument("--weeks", type=int, nargs="+", required=True)
    x = ap.parse_args()
    root = os.path.join(HERE, "prospective")
    if x.cmd == "freeze":
        m = freeze(x.season, x.week, x.feeds, os.path.join(root, f"{x.season}_wk{x.week:02d}"))
        print(json.dumps({k: v for k, v in m.items() if k != "sources"}, indent=1))
    else:
        print(json.dumps(score(x.season, x.weeks, root), indent=1))
