"""Today's games: apply everything the loop has learned to this week's engine feed and FanDuel lines.

    python -m postgame_review.live --week 13 --out /tmp/pgr_live \
        [--inactive 00-0036900 00-0039337 ...] [--weather weather.json] [--thresholds results.json]

For each player in dashboard/engine_feed/<season>_<week>_*.json and each of
receiving yards / receptions / rushing yards:
  book line (FanDuel main, latest pregame/direct_lines file), season average and
  last-3 average (from play-by-play, games before today), the matchup read the loop
  learned (defense bias), engine median, LEARNED median, P(over the book line),
  and the action: TAKE_OVER / TAKE_UNDER / STEP_UP <rung> / PASS, with the three
  features that moved the number most.

The learner is refit on every graded row up to last week (nothing from today).
Actions are only switched on if they passed the dev-weeks test (thresholds in
results.json from postgame_review.run); everything else prints as PASS with the
lean shown so a human can see it.
"""
from __future__ import annotations

import argparse
import os
import glob
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
import pandas as pd

from . import attribute as AT
from . import boxscore as B
from . import data as D
from . import decide as DC
from . import features as FE
from . import grade as GR
from . import learn as L

ROOT = D.ROOT
MK = {"rec_yds": ("receiving_yards", "alt_receiving_yards"), "receptions": ("receptions", None),
      "rush_yds": ("rushing_yards", "alt_rushing_yards")}
VOLMK = {"rec_yds": "targets", "receptions": "targets", "rush_yds": "rush_att"}
PLAIN = {"f_line_gap": "book line vs engine", "f_has_line": "has a book line", "f_player_resid": "engine keeps missing this player",
         "f_player_n": "games of history", "f_vol_resid": "role growing/shrinking vs engine", "f_snap_trend": "snap trend",
         "f_def_resid": "this defense vs this stat (learned)", "f_team_resid": "team bias (learned)", "f_exp_margin": "expected game script",
         "f_total_line": "game total", "f_absent": "teammates out", "f_qb_change": "QB change", "f_wind": "wind 15+",
         "f_precip": "rain/snow", "f_cold": "cold", "f_zone_fit": "route zones vs defense zones"}


def grid_from_feed(qd: dict, n=605):
    ps = {"p5": .05, "p10": .10, "p15": .15, "p20": .20, "p25": .25, "median": .50, "p75": .75, "p90": .90, "p95": .95}
    pts = sorted((ps[k], float(v)) for k, v in qd.items() if k in ps and v is not None)
    if len(pts) < 3:
        return None
    x, y = zip(*pts)
    lo = max(0.0, y[0] - (y[1] - y[0]))
    hi = y[-1] + 2 * (y[-1] - y[-2])
    return np.interp(np.linspace(0, 1, n), (0.0,) + x + (1.0,), (lo,) + y + (hi,))


def fd_lines(game_id: str):
    f = ROOT / f"pregame/direct_lines/{game_id}.json"
    if not f.exists():
        return {}, {}
    rows = json.load(open(f))["rows"]
    main, lad = {}, {}
    for r in rows:
        if r["book"] != "fanduel" or not r.get("player"):
            continue
        for mk, (m_main, m_alt) in MK.items():
            k = (D.norm_name(r["player"]), mk)
            if r["market"] == m_main:
                d = main.setdefault(k, {})
                d.setdefault("lines", {}).setdefault(r["line"], {})[r["side"].lower()] = r["american"]
            elif m_alt and r["market"] == m_alt and r["side"].lower() == "over":
                lad.setdefault(k, []).append((r["line"], r["american"]))
    out = {}
    for k, d in main.items():  # two main lines at once: keep the one nearest even money
        best = min(d["lines"].items(), key=lambda kv: abs(abs(kv[1].get("over", -110)) - 110) + abs(abs(kv[1].get("under", -110)) - 110))
        out[k] = dict(line=best[0], over_price=best[1].get("over", np.nan), under_price=best[1].get("under", np.nan))
    return out, lad


def live_rows(season, week, inactive=(), weather=None, feed_dir=None, games=None):
    g = D.games()
    gi = g[(g.season == season) & (g.week == week)].set_index("game_id")
    rows, Q, ladders = [], {}, []
    for f in sorted(glob.glob(str(Path(feed_dir or ROOT / "dashboard/engine_feed") / f"{season}_{week:02d}_*.json"))):
        feed = json.load(open(f))
        gid = feed["game_id"]
        if gid not in gi.index or (games and gid not in games):
            continue
        gr = gi.loc[gid]
        main, lad = fd_lines(gid)
        for p in feed["players"]:
            if p["player_id"] in inactive:
                continue
            for mk in MK:
                m = p["markets"].get(mk, {}).get("sim_v7_mc")
                if not m:
                    continue
                q = grid_from_feed(m.get("q", {}))
                if q is None or q[-1] <= 0:
                    continue
                vol = p["markets"].get(VOLMK[mk], {}).get("sim_v7_mc", {})
                home = p["team"] == gr.home_team
                ln = main.get((D.norm_name(p["player"]), mk), {})
                w = (weather or {}).get(gid, {})
                i = len(rows)
                Q[i] = q
                rows.append(dict(season=season, week=week, game_id=gid, team=p["team"], player_id=p["player_id"], player=p["player"],
                                 opp=gr.away_team if home else gr.home_team, market=mk, proj_med=GR.q_at(q, .5),
                                 proj_p10=GR.q_at(q, .1), proj_p90=GR.q_at(q, .9), vol_proj=vol.get("median"),
                                 actual=np.nan, played=True, line=ln.get("line", np.nan), over_price=ln.get("over_price", np.nan),
                                 under_price=ln.get("under_price", np.nan), exp_margin=gr.spread_line if home else -gr.spread_line,
                                 total_line=gr.total_line, wind=w.get("wind", 0), temp=w.get("temp", 60), precip=w.get("precip", 0),
                                 gameday=gr.gameday))
                for line, am in lad.get((D.norm_name(p["player"]), mk), []):
                    ladders.append(dict(game_id=gid, player_id=p["player_id"], mk=mk, line=line, american=am))
    return pd.DataFrame(rows), Q, pd.DataFrame(ladders, columns=["game_id", "player_id", "mk", "line", "american"])


def absent_live(R: pd.DataFrame, inactive) -> pd.Series:
    """Recent share of targets/carries belonging to today's inactive teammates."""
    hb = AT.history_box()
    out = []
    for r in R[["team", "market"]].itertuples(index=False):
        h = hb[(hb.team == r.team) & (hb.season == 2026)].sort_values("ord")
        last = h.game_id.drop_duplicates().tail(3)
        h = h[h.game_id.isin(last) & h.player_id.isin(inactive)]
        out.append(float(h.groupby("player_id").car_share.mean().sum() if r.market == "rush_yds" else h.groupby("player_id").tgt_share.mean().sum()))
    return pd.Series(out, index=R.index)


def prior_avgs(R: pd.DataFrame, season: int, week: int) -> pd.DataFrame:
    pg = B.player_games(season)
    pg = pg[pg.week < week].sort_values("week")
    col = {"rec_yds": "rec_yds", "receptions": "receptions", "rush_yds": "rush_yds"}
    a, l3 = [], []
    for r in R.itertuples():
        h = pg[pg.player_id == r.player_id][col[r.market]]
        a.append(h.mean() if len(h) else np.nan)
        l3.append(h.tail(3).mean() if len(h) else np.nan)
    return pd.DataFrame({"season_avg": a, "last3_avg": l3}, index=R.index)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--inactive", nargs="*", default=[])
    ap.add_argument("--weather", help="json {game_id: {wind, temp, precip}}")
    ap.add_argument("--thresholds", default=str(ROOT / "research/postgame_review_2026-12-06/results.json"))
    ap.add_argument("--scanner-card", help="market_scanner bet card csv to mark PRICE+READ rows")
    ap.add_argument("--out", required=True)
    ap.add_argument("--feed-dir", help="engine feed folder (default dashboard/engine_feed)")
    ap.add_argument("--games", nargs="*", help="only these game ids")
    ap.add_argument("--retro", action="store_true",
                    help="run after kickoff from pre-game inputs only (set POSTGAME_ASOF=<game date>); saved as retro_reads, never as pre-game reads")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    weather = json.load(open(a.weather)) if a.weather else None
    thr = json.load(open(a.thresholds))["thresholds"]

    # history: graded + attributed rows (all past weeks)
    G = GR.build()
    A = AT.attribute(G.drop(columns=["q"]))
    if a.retro and not os.environ.get("POSTGAME_ASOF"):
        raise SystemExit("--retro needs POSTGAME_ASOF=<game date> so no play from that day is visible")
    R, Q, lad = live_rows(a.season, a.week, set(a.inactive), weather, a.feed_dir, set(a.games or []))
    if R.empty:
        raise SystemExit("no engine feed rows for that week")
    R["absent_tgt_share"] = absent_live(R, set(a.inactive))
    R["absent_car_share"] = R.absent_tgt_share
    base = len(A)
    F = FE.build(pd.concat([A, R.drop(columns=["player", "over_price", "under_price"])], ignore_index=True))
    FL = F.iloc[base:].copy()
    FL.index = R.index
    # pre-game QB change from the point-in-time depth snapshot
    tg = pd.concat([B.team_games(s) for s in (2025, 2026)])
    tg = tg.sort_values(["season", "week"])
    last_qb = tg.groupby("team").qb_id.last()
    FL["prev_qb"] = FL.team.map(last_qb)
    FL["gameday"] = R.gameday
    FL["f_qb_change"] = FE.qb_change_pregame(FL)

    cols = L.feature_cols()
    lab = F.iloc[:base]
    lab = lab[lab.y.notna()]
    contrib_rows = []
    FL["adj"] = 0.0
    for mk in MK:
        tr = lab[lab.market == mk]
        m = L.ridge_fit(tr[cols].values, tr.y.values)
        te = FL.market == mk
        X = FL.loc[te, cols].values
        FL.loc[te, "adj"] = np.clip(L.ridge_pred(m, X), -L.CLIP, L.CLIP)
        z = (X - m["mu"]) / m["sd"] * m["beta"]
        for i, zi in zip(FL.index[te], z):
            zi = np.where(np.isin(cols, ["f_has_line", "f_player_n"]), 0, zi)
            top = np.argsort(-np.abs(zi))[:3]
            contrib_rows.append((i, "; ".join(f"{PLAIN.get(cols[j], cols[j])} {'+' if zi[j] > 0 else '-'}{abs(np.expm1(zi[j])):.0%}" for j in top if abs(zi[j]) > .01)))
    why = dict(contrib_rows)
    R["adj"] = FL.adj
    R = pd.concat([R, prior_avgs(R, a.season, a.week)], axis=1)
    R["matchup_learned"] = np.select([FL.f_def_resid >= .05, FL.f_def_resid <= -.05], ["soft (players beat the engine vs this D)", "tough"], "neutral")
    R["learned_med"] = [GR.q_at(np.clip((Q[i] + FE.K[mk]) * np.exp(ad) - FE.K[mk], 0, None), .5) for i, mk, ad in zip(R.index, R.market, R.adj)]
    R["p_over_line"] = [GR.p_ge(np.clip((Q[i] + FE.K[mk]) * np.exp(ad) - FE.K[mk], 0, None), ln + 1e-6) if ln == ln else np.nan
                        for i, mk, ad, ln in zip(R.index, R.market, R.adj, R.line)]
    R["why_moved"] = R.index.map(why)

    # decisions with the frozen thresholds
    W = R.assign(actual=-1.0, reasons="")
    Dc = DC.decide(W, Q, lad.assign(mk=lad.mk), ev_min=0.0, alt_p_min=0.25)
    Dc = Dc.drop(columns=["actual", "win", "profit", "reasons_last_game"])
    ok = [thr.get(x) is not None and e >= thr[x]["ev_min"] for x, e in zip(Dc.action, Dc.ev)]
    Dc["final_action"] = np.where(ok, Dc.action, "PASS")
    Dc["lean_if_not_validated"] = np.where(ok, "", Dc.action)
    M = R.merge(Dc[["game_id", "player_id", "market", "final_action", "lean_if_not_validated", "bet_line", "american", "p_model", "ev"]],
                on=["game_id", "player_id", "market"], how="left")
    if a.scanner_card:
        card = pd.read_csv(a.scanner_card)
        M["nkey"] = M.player.map(D.norm_name)
        M["action"] = M.final_action
        M = DC.join_scanner(card, M)
    cols_out = ["game_id", "team", "opp", "player", "market", "line", "season_avg", "last3_avg", "matchup_learned", "proj_med",
                "learned_med", "p_over_line", "final_action", "bet_line", "american", "p_model", "ev", "lean_if_not_validated", "why_moved"] + \
               (["price_and_read"] if "price_and_read" in M else [])
    M = M[cols_out].sort_values(["game_id", "market", "ev"], ascending=[True, True, False])
    M.to_csv(out / f"live_reads_{a.season}_w{a.week}.csv", index=False, float_format="%.3f")
    # keep a dated copy in the repo so the same-night game review can grade these exact pre-game reads
    keep = ROOT / "data/historical/pregame_reads" / f"{a.season}_wk{a.week:02d}"
    keep.mkdir(parents=True, exist_ok=True)
    kind = "retro_reads" if a.retro else "live_reads"
    M.to_csv(keep / f"{kind}__{datetime.now(timezone.utc):%Y%m%dT%H%MZ}__live_reads_{a.season}_w{a.week}.csv", index=False, float_format="%.3f")
    md = [f"# Learned reads, {a.season} week {a.week}", "",
          "Research only. Actions switched on only if they passed the dev-weeks test; others show as a lean.", "",
          "| game | player | market | book | season avg | last 3 | engine | learned | P(over) | action | why the number moved |",
          "|---|---|---|---:|---:|---:|---:|---:|---:|---|---|"]
    for r in M[M.line.notna()].itertuples():
        act = r.final_action if r.final_action != "PASS" else (f"pass (lean {r.lean_if_not_validated})" if r.lean_if_not_validated and r.lean_if_not_validated != "PASS" else "pass")
        if r.final_action == "STEP_UP":
            act = f"STEP UP {r.bet_line:g}+ at {r.american:+.0f} (P {r.p_model:.0%}, EV {r.ev:+.0%})"
        md.append(f"| {r.game_id[8:]} | {r.player} | {r.market} | {r.line:g} | {r.season_avg:.1f} | {r.last3_avg:.1f} | {r.proj_med:.0f} | "
                  f"{r.learned_med:.0f} | {r.p_over_line:.0%} | {act} | {r.why_moved} |")
    (out / f"live_reads_{a.season}_w{a.week}.md").write_text("\n".join(md))
    print("\n".join(md[:40]))


if __name__ == "__main__":
    main()
