"""Empirical SGP leg co-movement from nflverse play-by-play (research only, shadow, not wired anywhere).

Method (all walk-forward, no look-ahead):
  * Roles are chosen BEFORE each game from the player's trailing usage (last 8 games): QB1 = top trailing attempts on the
    team's previous-game roster, R1/R2 = top two trailing targets, RB1 = top trailing carries (non-QB).
  * A leg 'hits' when the player's game stat beats his own TRAILING 8-game quantile (median tier: > median;
    floor tier: >= 25th pct; ceiling tier: > 75th pct). Needs >= 4 prior games. A role player with no credited
    play in the game (0 attempts / 0 targets / 0 carries) is VOID and dropped, the same rule slips use.
  * Game legs use the consensus close from games.csv: total over/under close total_line, team win, team covers spread_line.
  * lift = P(A and B) / (P(A) P(B)). 1.00 = independent. 95% CI from a game-level bootstrap (2,000 draws).
Pair counts are team-games for same-team pairs and team-games vs opponent for opposing pairs (each game appears twice,
so opposing-pair CIs are a bit narrow; resampling is by game_id so both rows move together).
Caveat: thresholds are the player's own trailing quantiles, NOT sportsbook lines (no historical prop-line archive here).
"""
from __future__ import annotations
import json, sys, hashlib, datetime as dt
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[2]
NV = ROOT / "data/historical/nflverse"
OUT = Path(__file__).resolve().parent / "data"
PBP_FILES = [NV / f"pbp_{y}.parquet" for y in (2018, 2019, 2020, 2021, 2022, 2023, 2025)] + [NV / "pbp_2026_w1_13_pulled_20261208T1827ET.parquet"]
COLS = ["game_id", "season", "week", "season_type", "posteam", "defteam", "pass_attempt", "rush_attempt", "sack", "qb_scramble",
        "passer_player_id", "receiver_player_id", "rusher_player_id", "passing_yards", "receiving_yards", "rushing_yards",
        "complete_pass", "pass_touchdown", "rush_touchdown", "td_player_id", "qb_kneel", "two_point_attempt"]
WIN = 8; MIN_PRIOR = 4; NBOOT = 2000; SEED = 20261211


def load_pbp():
    fr = []
    for f in PBP_FILES:
        d = pd.read_parquet(f, columns=COLS)
        fr.append(d[(d.season_type == "REG") & (d.two_point_attempt != 1)])
    return pd.concat(fr, ignore_index=True)


def player_games(p):
    """One row per (game, team, player) with stat columns. Pure counting from plays."""
    pa = p[p.pass_attempt == 1]
    qb = pa.groupby(["game_id", "posteam", "passer_player_id"]).agg(att=("pass_attempt", "sum"), pass_yds=("passing_yards", "sum"), pass_td=("pass_touchdown", "sum")).reset_index().rename(columns={"passer_player_id": "pid"})
    rc = pa[pa.receiver_player_id.notna()].groupby(["game_id", "posteam", "receiver_player_id"]).agg(tgt=("pass_attempt", "sum"), rec=("complete_pass", "sum"), rec_yds=("receiving_yards", "sum"), rec_td=("pass_touchdown", "sum")).reset_index().rename(columns={"receiver_player_id": "pid"})
    ru = p[(p.rush_attempt == 1) & p.rusher_player_id.notna() & (p.qb_kneel != 1)].groupby(["game_id", "posteam", "rusher_player_id"]).agg(car=("rush_attempt", "sum"), rush_yds=("rushing_yards", "sum"), rush_td=("rush_touchdown", "sum")).reset_index().rename(columns={"rusher_player_id": "pid"})
    pg = qb.merge(rc, on=["game_id", "posteam", "pid"], how="outer").merge(ru, on=["game_id", "posteam", "pid"], how="outer")
    for c in ["att", "pass_yds", "pass_td", "tgt", "rec", "rec_yds", "rec_td", "car", "rush_yds", "rush_td"]:
        pg[c] = pg[c].fillna(0.0)
    # rec_td counts pass TDs on the receiver's targets (td_player_id check below keeps only the scorer)
    sc = p[(p.pass_touchdown == 1) & p.td_player_id.notna()][["game_id", "posteam", "td_player_id"]].assign(rtd=1).rename(columns={"td_player_id": "pid"})
    sc = sc.groupby(["game_id", "posteam", "pid"]).rtd.sum().reset_index()
    pg = pg.drop(columns=["rec_td"]).merge(sc, on=["game_id", "posteam", "pid"], how="left").rename(columns={"rtd": "rec_td"})
    pg["rec_td"] = pg.rec_td.fillna(0.0)
    pg["any_td"] = ((pg.rec_td + pg.rush_td) > 0).astype(float)
    meta = p.groupby("game_id").agg(season=("season", "first"), week=("week", "first")).reset_index()
    return pg.merge(meta, on="game_id").rename(columns={"posteam": "team"})


def team_games(p, games):
    tg = p[(p.pass_attempt == 1) | (p.rush_attempt == 1)].groupby(["game_id", "posteam"]).agg(t_pass_att=("pass_attempt", "sum"), t_rush_att=("rush_attempt", "sum")).reset_index().rename(columns={"posteam": "team"})
    g = games[games.game_id.isin(tg.game_id.unique())].dropna(subset=["home_score", "away_score"])
    h = g.assign(team=g.home_team, opp=g.away_team, pts=g.home_score, opp_pts=g.away_score, spread=g.spread_line)
    a = g.assign(team=g.away_team, opp=g.home_team, pts=g.away_score, opp_pts=g.home_score, spread=-g.spread_line)
    t = pd.concat([h, a])[["game_id", "season", "week", "team", "opp", "pts", "opp_pts", "spread", "total_line"]]
    t = t.merge(tg, on=["game_id", "team"], how="inner")
    t["margin"] = t.pts - t.opp_pts
    t["total"] = t.pts + t.opp_pts
    t["win"] = np.where(t.margin == 0, np.nan, (t.margin > 0).astype(float))
    cm = t.margin + t.spread
    t["cover"] = np.where(cm == 0, np.nan, (cm > 0).astype(float))
    tl = t.total - t.total_line
    t["total_over"] = np.where(tl == 0, np.nan, (tl > 0).astype(float))
    t["total_under"] = 1 - t.total_over
    return t.sort_values(["season", "week"]).reset_index(drop=True)


def add_trailing(pg, stat, key="pid"):
    """Trailing (last WIN games, strictly before this one) mean/median/q25/q75 and count for a player stat."""
    pg = pg.sort_values(["season", "week"]).copy()
    out = {f"{stat}_{k}": [] for k in ("n", "mean", "med", "q25", "q75")}
    idx = []
    for pid, g in pg.groupby(key, sort=False):
        v = g[stat].to_numpy(float)
        for i in range(len(v)):
            h = v[max(0, i - WIN):i]
            idx.append(g.index[i])
            out[f"{stat}_n"].append(len(h))
            if len(h) >= MIN_PRIOR:
                out[f"{stat}_mean"].append(h.mean()); out[f"{stat}_med"].append(np.median(h))
                out[f"{stat}_q25"].append(np.quantile(h, .25)); out[f"{stat}_q75"].append(np.quantile(h, .75))
            else:
                for k in ("mean", "med", "q25", "q75"): out[f"{stat}_{k}"].append(np.nan)
    tr = pd.DataFrame(out, index=idx)
    return pg.join(tr)


def build_wide(pg, tg):
    pg = pg.reset_index(drop=True)
    pg["is_qb_hist"] = pg.att >= 5
    for s in ("pass_yds", "rec_yds", "rush_yds", "rec", "att", "tgt", "car"):
        pg = add_trailing(pg, s)
    # carries by non-QBs only for RB1 (trailing attempts mean marks QBs)
    pg["trail_att"] = pg.att_mean.fillna(0)
    rows = []
    # prior-game roster per team
    tg = tg.sort_values(["season", "week"])
    last_game = {}
    pgi = {k: v for k, v in pg.groupby(["game_id", "team"])}
    for r in tg.itertuples():
        key = (r.game_id, r.team)
        prev = last_game.get(r.team)
        last_game[r.team] = key
        if prev is None or key not in pgi:
            continue
        # candidates = players on the team's previous game; use their trailing means AS OF THAT GAME is not needed: use
        # their trailing stats in the CURRENT game row if present, otherwise skip (player absent = void role).
        cand_prev = pgi.get(prev)
        if cand_prev is None:
            continue
        cur = pgi[key].set_index("pid")
        # ex-ante ranking uses trailing means stored on each player's CURRENT-game row (trailing = games before it)
        pool = cand_prev.pid.unique()
        # players in pool who did not play now are VOID for that role: we still rank on their last-known trailing
        pv = cand_prev.set_index("pid")
        def rank(col, ascending=False):
            s = {}
            for pid in pool:
                if pid in cur.index and not np.isnan(cur.at[pid, col]):
                    s[pid] = cur.at[pid, col]
                elif pid in pv.index and not np.isnan(pv.at[pid, col]):
                    s[pid] = pv.at[pid, col]
            return sorted(s, key=lambda k: -s[k])
        qbs = rank("att_mean"); rs = rank("tgt_mean"); rbs = [p for p in rank("car_mean") if (p not in cur.index or cur.at[p, "trail_att"] < 3) and (p not in pv.index or pv.at[p, "trail_att"] < 3)]
        roles = {"QB1": qbs[:1], "R1": rs[:1], "R2": rs[1:2], "RB1": rbs[:1]}
        row = {"game_id": r.game_id, "team": r.team}
        for role, pl in roles.items():
            if not pl: continue
            pid = pl[0]
            if pid not in cur.index: continue  # absent from game = void
            c = cur.loc[pid]
            row[f"{role}_pid"] = pid
            if role == "QB1" and c.att > 0:
                row["QB1_pass_yds"] = c.pass_yds; row["QB1_pass_td"] = c.pass_td
                for t in ("med", "q25", "q75"): row[f"QB1_pass_yds_{t}"] = c.pass_yds_med if t == "med" else (c.pass_yds_q25 if t == "q25" else c.pass_yds_q75)
            if role in ("R1", "R2") and c.tgt > 0:
                row[f"{role}_rec_yds"] = c.rec_yds; row[f"{role}_rec"] = c.rec; row[f"{role}_td"] = c.any_td
                for nm, col in (("rec_yds", "rec_yds"), ("rec", "rec")):
                    for t in ("med", "q25", "q75"): row[f"{role}_{nm}_{t}"] = c[f"{col}_{t}"]
            if role == "RB1" and c.car > 0:
                row["RB1_rush_yds"] = c.rush_yds; row["RB1_td"] = c.any_td
                for t in ("med", "q25", "q75"): row[f"RB1_rush_yds_{t}"] = c[f"rush_yds_{t}"]
        rows.append(row)
    w = pd.DataFrame(rows).merge(tg, on=["game_id", "team"])
    return w


def tier_events(w):
    """Add boolean (0/1/NaN) event columns for each yardage stat and tier."""
    for role, stat in (("QB1", "pass_yds"), ("R1", "rec_yds"), ("R2", "rec_yds"), ("RB1", "rush_yds"), ("R1", "rec"), ("R2", "rec")):
        v = f"{role}_{stat}" if not (stat == "rec") else f"{role}_rec"
        if v not in w: continue
        m, q25, q75 = (w[f"{v}_{t}"] for t in ("med", "q25", "q75"))
        ok = w[v].notna() & m.notna()
        w[f"ev_{v}_med"] = np.where(ok, (w[v] > m).astype(float), np.nan)
        w[f"ev_{v}_floor"] = np.where(ok & (q25 > 0), (w[v] >= q25).astype(float), np.nan)
        w[f"ev_{v}_ceil"] = np.where(ok, (w[v] > q75).astype(float), np.nan)
    w["ev_QB1_pass_td2"] = np.where(w.QB1_pass_td.notna(), (w.QB1_pass_td >= 2).astype(float), np.nan)
    w["ev_R1_td"] = np.where(w.R1_td.notna(), w.R1_td, np.nan)
    w["ev_RB1_td"] = np.where(w.RB1_td.notna(), w.RB1_td, np.nan)
    return w


def attach_opp(w):
    o = w.copy()
    keep = [c for c in o.columns if c.startswith("ev_") or c in ("game_id", "team", "t_pass_att", "t_rush_att", "QB1_pass_yds", "RB1_rush_yds", "R1_rec_yds")]
    o = o[keep]
    o.columns = [f"opp_{c}" if c not in ("game_id",) else c for c in o.columns]
    o = o.rename(columns={"opp_team": "opp"})
    w = w.merge(o, on=["game_id", "opp"], how="left")
    # team pass-attempt events vs own trailing median (team-level)
    for col in ("t_pass_att", "t_rush_att"):
        w = w.sort_values(["season", "week"])
        w[f"{col}_prior_med"] = w.groupby("team")[col].transform(lambda s: s.shift(1).rolling(WIN, min_periods=MIN_PRIOR).median())
        w[f"ev_{col}_med"] = np.where(w[f"{col}_prior_med"].notna(), (w[col] > w[f"{col}_prior_med"]).astype(float), np.nan)
    o2 = w[["game_id", "team", "ev_t_pass_att_med", "ev_t_rush_att_med"]].rename(columns={"team": "opp", "ev_t_pass_att_med": "opp_ev_t_pass_att_med", "ev_t_rush_att_med": "opp_ev_t_rush_att_med"})
    w = w.merge(o2, on=["game_id", "opp"], how="left")
    w["fav3"] = (w.spread >= 3).astype(float)  # team favored by 3+
    w["dog3"] = (w.spread <= -3).astype(float)
    w["ev_game_total_over"] = w.total_over
    w["ev_game_total_under"] = w.total_under
    w["ev_team_win"] = w.win
    w["ev_team_cover"] = w.cover
    return w


def lift_stats(w, a, b, cond=None, rng=None, nboot=NBOOT):
    d = w if cond is None else w[cond(w)]
    d = d[[a, b, "game_id", "season"]].dropna()
    n = len(d)
    if n < 30: return {"a": a, "b": b, "n": n, "note": "n<30: unknown"}
    A = d[a].to_numpy(float); B = d[b].to_numpy(float)
    pa, pb, pab = A.mean(), B.mean(), (A * B).mean()
    def lift(x, y):
        return (x * y).mean() / (x.mean() * y.mean()) if x.mean() > 0 and y.mean() > 0 else np.nan
    phi = np.corrcoef(A, B)[0, 1] if A.std() > 0 and B.std() > 0 else np.nan
    gid, inv = np.unique(d.game_id.to_numpy(), return_inverse=True)
    G = len(gid)
    cnt = np.zeros((G, 4)); np.add.at(cnt, inv, np.c_[A, B, A * B, np.ones(n)])
    rng = rng or np.random.default_rng(SEED)
    bs = []
    for _ in range(nboot):
        s = cnt[rng.integers(0, G, G)].sum(0)
        if s[0] > 0 and s[1] > 0 and s[3] > 0: bs.append((s[2] / s[3]) / ((s[0] / s[3]) * (s[1] / s[3])))
    lo, hi = np.percentile(bs, [2.5, 97.5])
    per = {}
    for s_, g in d.groupby("season"):
        x, y = g[a].to_numpy(float), g[b].to_numpy(float)
        if len(g) >= 30: per[int(s_)] = round(float(lift(x, y)), 3)
    above = sum(1 for v in per.values() if v > 1); below = sum(1 for v in per.values() if v < 1)
    return {"a": a, "b": b, "n": int(n), "games": int(G), "p_a": round(pa, 4), "p_b": round(pb, 4), "p_ab": round(pab, 4), "p_ab_if_indep": round(pa * pb, 4),
            "lift": round(float(lift(A, B)), 3), "lift_ci95": [round(float(lo), 3), round(float(hi), 3)], "phi": round(float(phi), 3),
            "seasons_lift_gt1": above, "seasons_lift_lt1": below, "seasons_n": len(per), "lift_by_season": per}


def main():
    games = pd.read_csv(NV / "games.csv")
    p = load_pbp()
    pg = player_games(p)
    tg = team_games(p, games)
    w = attach_opp(tier_events(build_wide(pg, tg)))
    w.to_parquet(OUT / "_team_game_wide.parquet") if "--keep" in sys.argv else None
    rng = np.random.default_rng(SEED)
    E = lambda role, stat, tier: f"ev_{role}_{stat}_{tier}"
    pairs = []
    def add(group, name, a, b, cond=None, note=""):
        r = lift_stats(w, a, b, cond, rng); r.update({"group": group, "name": name, "note": r.get("note", note)}); pairs.append(r)
    t = "med"
    # same team
    add("same_team", "QB1 pass yds x R1 rec yds", E("QB1", "pass_yds", t), E("R1", "rec_yds", t))
    add("same_team", "QB1 pass yds x R2 rec yds", E("QB1", "pass_yds", t), E("R2", "rec_yds", t))
    add("same_team", "QB1 pass yds x R1 receptions", E("QB1", "pass_yds", t), E("R1", "rec", t))
    add("same_team", "QB1 pass yds x RB1 rush yds", E("QB1", "pass_yds", t), E("RB1", "rush_yds", t))
    add("same_team", "R1 rec yds x R2 rec yds", E("R1", "rec_yds", t), E("R2", "rec_yds", t))
    add("same_team", "R1 rec yds x RB1 rush yds", E("R1", "rec_yds", t), E("RB1", "rush_yds", t))
    add("same_team", "R1 rec yds x R1 receptions (same player)", E("R1", "rec_yds", t), E("R1", "rec", t))
    add("same_team", "RB1 rush yds x team pass attempts (>trailing median)", E("RB1", "rush_yds", t), "ev_t_pass_att_med")
    add("same_team", "RB1 rush yds x team rush attempts (>trailing median)", E("RB1", "rush_yds", t), "ev_t_rush_att_med")
    add("same_team", "QB1 pass yds x team pass attempts", E("QB1", "pass_yds", t), "ev_t_pass_att_med")
    add("same_team", "QB1 2+ pass TD x R1 anytime TD", "ev_QB1_pass_td2", "ev_R1_td")
    add("same_team", "RB1 anytime TD x R1 anytime TD", "ev_RB1_td", "ev_R1_td")
    add("same_team", "R1 rec yds x team pass attempts (>trailing median)", E("R1", "rec_yds", t), "ev_t_pass_att_med")
    add("same_team", "R2 rec yds x team pass attempts (>trailing median)", E("R2", "rec_yds", t), "ev_t_pass_att_med")
    add("same_team", "R1 rec yds x R1 anytime TD (same player)", E("R1", "rec_yds", t), "ev_R1_td")
    add("same_team", "RB1 rush yds x RB1 anytime TD (same player)", E("RB1", "rush_yds", t), "ev_RB1_td")
    # script / result
    add("script", "RB1 rush yds x team win", E("RB1", "rush_yds", t), "ev_team_win")
    add("script", "RB1 rush yds x team covers", E("RB1", "rush_yds", t), "ev_team_cover")
    add("script", "QB1 pass yds x team win", E("QB1", "pass_yds", t), "ev_team_win")
    add("script", "R1 rec yds x team win", E("R1", "rec_yds", t), "ev_team_win")
    add("script", "RB1 anytime TD x team win", "ev_RB1_td", "ev_team_win")
    add("script", "RB1 rush yds x game total over (close)", E("RB1", "rush_yds", t), "ev_game_total_over")
    add("script", "RB1 rush yds x game total under (close)", E("RB1", "rush_yds", t), "ev_game_total_under")
    add("script", "R1 rec yds x game total over (close)", E("R1", "rec_yds", t), "ev_game_total_over")
    add("script", "R1 rec yds x game total under (close)", E("R1", "rec_yds", t), "ev_game_total_under")
    add("script", "QB1 pass yds x game total over (close)", E("QB1", "pass_yds", t), "ev_game_total_over")
    add("script", "RB1 rush yds x team win, team favored 3+", E("RB1", "rush_yds", t), "ev_team_win", lambda d: d.fav3 == 1)
    add("script", "RB1 rush yds x team win, team underdog 3+", E("RB1", "rush_yds", t), "ev_team_win", lambda d: d.dog3 == 1)
    add("script", "R1 rec yds x team win, team favored 3+", E("R1", "rec_yds", t), "ev_team_win", lambda d: d.fav3 == 1)
    add("script", "R1 rec yds x team win, team underdog 3+", E("R1", "rec_yds", t), "ev_team_win", lambda d: d.dog3 == 1)
    # opposing
    add("opposing", "RB1 rush yds x opp RB1 rush yds", E("RB1", "rush_yds", t), "opp_" + E("RB1", "rush_yds", t))
    add("opposing", "RB1 rush yds x opp QB1 pass yds", E("RB1", "rush_yds", t), "opp_" + E("QB1", "pass_yds", t))
    add("opposing", "RB1 rush yds x opp team pass attempts", E("RB1", "rush_yds", t), "opp_ev_t_pass_att_med")
    add("opposing", "QB1 pass yds x opp QB1 pass yds", E("QB1", "pass_yds", t), "opp_" + E("QB1", "pass_yds", t))
    add("opposing", "R1 rec yds x opp R1 rec yds", E("R1", "rec_yds", t), "opp_" + E("R1", "rec_yds", t))
    add("opposing", "QB1 pass yds x opp RB1 rush yds", E("QB1", "pass_yds", t), "opp_" + E("RB1", "rush_yds", t))
    # tiers: same pair at floor / median / ceiling
    for a, b, nm in ((("QB1", "pass_yds"), ("R1", "rec_yds"), "QB1 x R1"), (("R1", "rec_yds"), ("R2", "rec_yds"), "R1 x R2"), (("QB1", "pass_yds"), ("RB1", "rush_yds"), "QB1 x RB1")):
        for tier in ("floor", "med", "ceil"):
            add("cushion_tiers", f"{nm} rec/pass/rush yds at {tier}", E(a[0], a[1], tier), E(b[0], b[1], tier))
    add("cushion_tiers", "RB1 rush yds x team win at floor", E("RB1", "rush_yds", "floor"), "ev_team_win")
    add("cushion_tiers", "RB1 rush yds x team win at median", E("RB1", "rush_yds", "med"), "ev_team_win")
    add("cushion_tiers", "RB1 rush yds x team win at ceiling", E("RB1", "rush_yds", "ceil"), "ev_team_win")
    add("cushion_tiers", "R1 rec yds x R1 receptions both at floor", E("R1", "rec_yds", "floor"), E("R1", "rec", "floor"))
    # script dependence of single legs: P(leg | spread bucket)
    buckets = []
    for lab, f in (("fav 6+", lambda d: d.spread >= 6), ("fav 3-5.5", lambda d: (d.spread >= 3) & (d.spread < 6)), ("pick-ish (<3)", lambda d: d.spread.abs() < 3), ("dog 3-5.5", lambda d: (d.spread <= -3) & (d.spread > -6)), ("dog 6+", lambda d: d.spread <= -6)):
        d = w[f(w)]
        row = {"bucket": lab, "team_games": int(len(d))}
        for ev in (E("RB1", "rush_yds", "med"), E("R1", "rec_yds", "med"), E("QB1", "pass_yds", "med"), "ev_t_pass_att_med", "ev_t_rush_att_med"):
            s = d[ev].dropna(); row[ev] = {"p": round(float(s.mean()), 4) if len(s) else None, "n": int(len(s))}
        buckets.append(row)
    # three-leg: total over x R1 x opp R1; QB1 x R1 x R2; QB1 x R1 x total over
    def tri(name, cols, cond=None):
        d = w if cond is None else w[cond(w)]
        d = d[cols + ["game_id"]].dropna()
        X = d[cols].to_numpy(float); n = len(d)
        if n < 30: return {"name": name, "n": n, "note": "n<30: unknown"}
        pj = X.prod(1).mean(); pi = np.prod(X.mean(0))
        gid, inv = np.unique(d.game_id.to_numpy(), return_inverse=True); G = len(gid)
        cnt = np.zeros((G, len(cols) + 2)); np.add.at(cnt, inv, np.c_[X, X.prod(1), np.ones(n)])
        r2 = np.random.default_rng(SEED); bs = []
        for _ in range(NBOOT):
            s = cnt[r2.integers(0, G, G)].sum(0); m = s[:len(cols)] / s[-1]
            if (m > 0).all(): bs.append((s[len(cols)] / s[-1]) / np.prod(m))
        return {"name": name, "legs": cols, "n": int(n), "games": int(G), "p_joint": round(float(pj), 4), "p_if_indep": round(float(pi), 4), "lift": round(float(pj / pi), 3), "lift_ci95": [round(float(np.percentile(bs, 2.5)), 3), round(float(np.percentile(bs, 97.5)), 3)]}
    tris = [
        tri("QB1 pass yds x R1 rec yds x R2 rec yds (same team, median)", [E("QB1", "pass_yds", t), E("R1", "rec_yds", t), E("R2", "rec_yds", t)]),
        tri("QB1 pass yds x R1 rec yds x game total over (close)", [E("QB1", "pass_yds", t), E("R1", "rec_yds", t), "ev_game_total_over"]),
        tri("R1 rec yds x opp R1 rec yds x game total over (close)", [E("R1", "rec_yds", t), "opp_" + E("R1", "rec_yds", t), "ev_game_total_over"]),
        tri("RB1 rush yds x team win x game total under (close)", [E("RB1", "rush_yds", t), "ev_team_win", "ev_game_total_under"]),
        tri("QB1 pass yds x R1 rec yds x RB1 rush yds (same team)", [E("QB1", "pass_yds", t), E("R1", "rec_yds", t), E("RB1", "rush_yds", t)]),
        tri("R1 rec yds x R1 receptions x QB1 pass yds (same player + QB)", [E("R1", "rec_yds", t), E("R1", "rec", t), E("QB1", "pass_yds", t)]),
        tri("R1 rec yds x R2 rec yds x game total over (close)", [E("R1", "rec_yds", t), E("R2", "rec_yds", t), "ev_game_total_over"]),
        tri("R1 rec yds x team pass attempts x game total over (close)", [E("R1", "rec_yds", t), "ev_t_pass_att_med", "ev_game_total_over"]),
        tri("RB1 rush yds x team win x RB1 anytime TD (same player + result)", [E("RB1", "rush_yds", t), "ev_team_win", "ev_RB1_td"]),
        tri("RB1 rush yds x team win x R1 rec yds (same team, floor tier)", [E("RB1", "rush_yds", "floor"), "ev_team_win", E("R1", "rec_yds", "floor")]),
    ]
    # placebo: pair an event with an event from a DIFFERENT game in the same season-week; lift must be ~1.00
    placebo = []
    prng = np.random.default_rng(SEED + 1)
    def shuffled(col):
        out = np.full(len(w), np.nan); gid = w.game_id.to_numpy(); vals = w[col].to_numpy(float)
        for _, ix in w.groupby(["season", "week"]).indices.items():
            for i in ix:
                for _try in range(20):
                    j = ix[prng.integers(0, len(ix))]
                    if gid[j] != gid[i]: out[i] = vals[j]; break
        return out
    for a, b, nm in ((E("QB1", "pass_yds", t), E("R1", "rec_yds", t), "QB1 pass yds x R1 rec yds, different games"), (E("RB1", "rush_yds", t), "ev_team_win", "RB1 rush yds x team win, different games"), (E("R1", "rec_yds", t), "ev_game_total_over", "R1 rec yds x total over, different games")):
        w["_ctl"] = shuffled(b); r = lift_stats(w, a, "_ctl", None, prng); r.update({"group": "placebo", "name": nm}); placebo.append(r)
    w.drop(columns="_ctl", inplace=True)
    meta = {"method": __doc__.strip().split("\n")[0], "pbp_files": [f.name for f in PBP_FILES], "pbp_seasons": sorted(int(x) for x in p.season.unique()), "missing_seasons": ["2024 pbp not on box"],
            "team_games_with_roles": int(len(w)), "games": int(w.game_id.nunique()), "window": WIN, "min_prior": MIN_PRIOR, "bootstrap": NBOOT, "seed": SEED,
            "games_csv_sha256": hashlib.sha256((NV / "games.csv").read_bytes()).hexdigest()[:16], "computed_et": dt.datetime.now().astimezone().strftime("%Y-%m-%d %H:%M %Z"),
            "pbp_2026_pull": "pbp_2026_w1_13_pulled_20261208T1827ET (see its .provenance.json)"}
    (OUT / "empirical_pairs.json").write_text(json.dumps({"meta": meta, "pairs": pairs, "spread_bucket_leg_rates": buckets, "three_leg": tris, "placebo_control": placebo}, indent=1))
    print(json.dumps(meta)); print(len(pairs), "pairs")


if __name__ == "__main__":
    main()
