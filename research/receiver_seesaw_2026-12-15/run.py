"""Evans / Samuel receiving seesaw: reconstruction, defensive profiles, hypothesis tests, LAC application.

    python -m research.receiver_seesaw_2026-12-15.run   (not importable: hyphenated) ->
    python research/receiver_seesaw_2026-12-15/run.py [--out research/receiver_seesaw_2026-12-15/out]

Everything pregame uses weeks strictly before the game. Dev = 2024-2025 seasons, held-out = 2026 wk1-14.
Writes JSON/CSV into --out; README.md in this folder is written by hand from those files.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engines import receiver_redistribution as R  # noqa: E402

HERE = Path(__file__).resolve().parent
SF_GAMES = {6: "2026_06_WAS_SF", 10: "2026_10_SF_DAL", 11: "2026_11_MIN_SF", 12: "2026_12_SEA_SF",
            13: "2026_13_SF_NYG", 14: "2026_14_LA_SF"}
OPP = {6: "WAS", 10: "DAL", 11: "MIN", 12: "SEA", 13: "NYG", 14: "LA"}
FOCUS = {"00-0031408": "Mike Evans", "00-0035719": "Deebo Samuel", "00-0030279": "Keenan Allen",
         "00-0033288": "George Kittle", "00-0033280": "Christian McCaffrey"}
EVANS, SAMUEL, ALLEN, KITTLE, CMC = FOCUS


# --------------------------------------------------------------------------------------------- helpers
def team_games(season: int) -> pd.DataFrame:
    g = pd.read_csv(ROOT / "data/historical/nflverse/games.csv")
    g = g[(g.season == season) & (g.game_type == "REG")]
    rows = []
    for r in g.itertuples():
        for team, opp in ((r.home_team, r.away_team), (r.away_team, r.home_team)):
            rows.append(dict(game_id=r.game_id, week=r.week, team=team, opp=opp, gameday=pd.Timestamp(r.gameday)))
    tg = pd.DataFrame(rows).sort_values(["team", "week"])
    tg["rest_days"] = tg.groupby("team").gameday.diff().dt.days
    return tg


def active_set(season: int) -> set:
    sn = R.snaps(season)
    sn = sn[sn.offense_snaps > 0]
    pos = {}
    for f in ["ros_2025.parquet", "ros_2026.parquet", "roster_weekly_2026.parquet"]:
        p = R.NFLV / f
        if p.exists():
            r = pd.read_parquet(p, columns=["gsis_id", "full_name", "team"]).dropna()
            pos.update({(n, t): g for g, n, t in zip(r.gsis_id, r.full_name, r.team)})
    gs = sn.gsis.copy()
    miss = gs.isna()
    gs[miss] = [pos.get((n, t)) for n, t in zip(sn.player[miss], sn.team[miss])]
    return set(zip(sn.game_id, gs.dropna())) | {(g, x) for g, x in zip(sn.game_id[gs.notna()], gs[gs.notna()])}


def injuries(season: int) -> pd.DataFrame:
    if season == 2026:
        f = sorted(R.NFLV.glob("injuries_2026_pulled_*.parquet"))[-1]
    else:
        f = R.NFLV / f"injuries_{season}.parquet"
    if not f.exists():
        return pd.DataFrame(columns=["gsis_id", "week", "report_status", "practice_status"])
    i = pd.read_parquet(f)
    i = i[i.game_type == "REG"] if "game_type" in i else i
    return i[["gsis_id", "week", "team", "report_status", "practice_status", "report_primary_injury"]]


# --------------------------------------------------------------------------------------------- Phase 1-2
def phase1(t26, p26, out):
    sn = R.snaps(2026)
    L = R.receiver_game_ledger(t26, p26, sn, "SF", SF_GAMES.values())
    L.to_csv(out / "ledger_sf_receivers_wk6_10_14.csv", index=False)
    # reconciliation: gamebook receiving tables + the five ESPN screenshots Rico sent (12-15)
    gb = pd.read_csv(ROOT / "data/gamebooks/2026/combined/receiving.csv")
    gb = gb[(gb.scope == "final") & (gb.is_total.astype(str).str.lower() == "false") & (gb.team_abbr == "SF")]
    shots = json.load(open(HERE / "screenshot_box_scores.json"))
    rec = []
    for r in L.itertuples():
        g = gb[(gb.nflverse_game_id == r.game_id) & (gb.player == r.player)]
        s = shots["games"].get(r.game_id, {}).get(r.player)
        row = dict(game_id=r.game_id, player=r.player, pbp=[r.targets, r.rec, r.yds, r.long])
        row["gamebook"] = [int(g.tar.iloc[0]), int(g.rec.iloc[0]), float(g.yds.iloc[0]), float(g.lg.iloc[0])] if len(g) else None
        row["screenshot"] = s
        row["gamebook_match"] = None if row["gamebook"] is None else row["gamebook"] == row["pbp"]
        row["screenshot_match"] = None if s is None else [int(x) for x in s] == [int(x) for x in row["pbp"]]
        rec.append(row)
    rp = {"rows": rec,
          "gamebook_checked": sum(r["gamebook_match"] is not None for r in rec),
          "gamebook_mismatch": [r for r in rec if r["gamebook_match"] is False],
          "screenshot_checked": sum(r["screenshot_match"] is not None for r in rec),
          "screenshot_mismatch": [r for r in rec if r["screenshot_match"] is False]}
    (out / "reconciliation.json").write_text(R.dumps(rp))
    # passing volume / script per game
    vol = []
    for wk, gid in SF_GAMES.items():
        pl = p26[(p26.game_id == gid) & (p26.posteam == "SF")]
        fin = p26[p26.game_id == gid].iloc[-1]
        sf_pts = fin.home_score if fin.home_team == "SF" else fin.away_score
        op_pts = fin.away_score if fin.home_team == "SF" else fin.home_score
        vol.append(dict(week=wk, game_id=gid, opp=OPP[wk], sf_pts=int(sf_pts), opp_pts=int(op_pts),
                        dropbacks=int((pl.qb_dropback == 1).sum()), targets=int(((pl.pass_attempt == 1) & (pl.sack != 1) & pl.receiver_player_id.notna()).sum()),
                        designed_runs=int(((pl.rush_attempt == 1) & (pl.qb_scramble != 1)).sum()),
                        passer=",".join(sorted(pl.passer_player_name.dropna().unique())),
                        mean_score_diff_on_dropbacks=round(float(pl[pl.qb_dropback == 1].score_differential.mean()), 1)))
    pd.DataFrame(vol).to_csv(out / "sf_game_volume.csv", index=False)
    return L, rp


# --------------------------------------------------------------------------------------------- Phase 3-4
def phase3_4(t26, out):
    profiles, matrix = {}, []
    for wk, opp in {**OPP, 15: "LAC"}.items():
        profiles[f"{opp}_before_wk{wk}"] = {w: R.defense_profile(t26, opp, wk, n) for w, n in (("season", None), ("last5", 5), ("last3", 3))}
    for wk, gid in SF_GAMES.items():
        opp = OPP[wk]
        cells = R.defense_cells(t26, opp, wk)
        row = {"week": wk, "game_id": gid, "opp": opp}
        g = t26[(t26.game_id == gid) & (t26.posteam == "SF")]
        for pid, nm in FOCUS.items():
            mix = R.receiver_mix(t26, pid, wk, 2026)
            row[f"{nm}|compat"] = R.compatibility(mix, cells)
            row[f"{nm}|mix_n"] = mix.get("n")
            x = g[g.receiver_player_id == pid]
            row[f"{nm}|targets"] = int(len(x)) if len(x) or pid in set(g.receiver_player_id) else 0
            row[f"{nm}|yds"] = float(x.yds.sum())
        matrix.append(row)
    M = pd.DataFrame(matrix)
    M.to_csv(out / "matchup_matrix.csv", index=False)
    (out / "defense_profiles.json").write_text(R.dumps(profiles))
    # receiver profiles + archetypes (as of wk15, 2026 prior targets; career 2024-25 shown separately)
    return M, profiles


# --------------------------------------------------------------------------------------------- league panel
def build_panel(season: int, t: pd.DataFrame) -> pd.DataFrame:
    """Player-game panel with pregame features (prior weeks only)."""
    act = active_set(season)
    tg = team_games(season)
    inj = injuries(season)
    injq = {(g, w): s for g, w, s in zip(inj.gsis_id, inj.week, inj.report_status)}
    pract = {(g, w): s for g, w, s in zip(inj.gsis_id, inj.week, inj.practice_status)}
    team_tg = t.groupby(["game_id", "posteam"]).size().rename("team_tgts")
    pg = t.groupby(["game_id", "week", "posteam", "defteam", "receiver_player_id"]).agg(
        tgts=("yds", "size"), yds=("yds", "sum"), pos=("pos", "first")).reset_index()
    pg = pg.join(team_tg, on=["game_id", "posteam"])
    pg["share"] = pg.tgts / pg.team_tgts
    # defense cells per (defense, week) and receiver mixes per (player, week) -- prior weeks only
    weeks = sorted(t.week.unique())
    cell_cache = {}
    for d in t.defteam.dropna().unique():
        for w in weeks:
            if w < 3:
                continue
            cell_cache[(d, w)] = {f"{r.depth}_{r.side}": float(r.adj_epa) for r in R.defense_cells(t, d, w).itertuples()}
    rows = []
    for team in sorted(t.posteam.dropna().unique()):
        games = tg[tg.team == team].sort_values("week")
        tt = t[t.posteam == team]
        receivers = tt.receiver_player_id.unique()
        for gr in games.itertuples():
            if gr.week < 4:
                continue
            prior_games = games[games.week < gr.week].game_id.tolist()
            if len(prior_games) < 3:
                continue
            prior = tt[tt.game_id.isin(prior_games)]
            ptm = prior.groupby("game_id").size()
            for rid in receivers:
                act_prior = [g for g in prior_games if (g, rid) in act]
                if len(act_prior) < 3:
                    continue
                pr = prior[(prior.receiver_player_id == rid) & prior.game_id.isin(act_prior)]
                prior_share = len(pr) / ptm.reindex(act_prior).fillna(0).sum() if ptm.reindex(act_prior).fillna(0).sum() else 0
                if prior_share < 0.05:
                    continue
                active = (gr.game_id, rid) in act
                cur = pg[(pg.game_id == gr.game_id) & (pg.receiver_player_id == rid)]
                mixd = pr[pr.depth.notna() & pr.side.notna()]
                w = (mixd.groupby(["depth", "side"]).size() / max(len(mixd), 1))
                cells = cell_cache.get((gr.opp, gr.week), {})
                compat = sum(v * cells.get(f"{d}_{s}", 0.0) for (d, s), v in w.items()) if len(mixd) else 0.0
                last_active = max([g for g in prior_games if (g, rid) in act], key=lambda g: games[games.game_id == g].week.iloc[0])
                gap_weeks = gr.week - int(games[games.game_id == last_active].week.iloc[0])
                rows.append(dict(season=season, game_id=gr.game_id, week=gr.week, team=team, opp=gr.opp, player_id=rid,
                                 pos=pr.pos.iloc[0] if len(pr) else "UNK", active=active, prior_share=prior_share,
                                 prior_ypt=float(pr.yds.mean()) if len(pr) else np.nan,
                                 prior_adot=float(pr.air_yards.mean()) if len(pr) else np.nan,
                                 prior_tgt_pg=len(pr) / len(act_prior), compat=compat,
                                 tgts=int(cur.tgts.iloc[0]) if len(cur) else 0, yds=float(cur.yds.iloc[0]) if len(cur) else 0.0,
                                 team_tgts=int(team_tg.get((gr.game_id, team), 0)),
                                 inj_status=injq.get((rid, gr.week)), practice=pract.get((rid, gr.week)),
                                 rest_days=gr.rest_days, gap_weeks=gap_weeks))
    P = pd.DataFrame(rows)
    P["share"] = np.where(P.team_tgts > 0, P.tgts / P.team_tgts.replace(0, np.nan), 0)
    P = fresh_vacated(P)
    P["q_flag"] = P.inj_status.isin(["Questionable", "Doubtful"]).astype(int)
    P["limited_practice"] = P.practice.fillna("").str.contains("Limited|Did Not").astype(int)
    P["returning"] = (P.gap_weeks >= 3).astype(int)   # missed >= 2 games (>= ~14 days) since last active game
    P["short_week"] = (P.rest_days <= 5).astype(int)
    return P


def fresh_vacated(P: pd.DataFrame) -> pd.DataFrame:
    """Vacated share = prior shares of receivers who were active in the team's previous game and are inactive now.

    Long-term absentees are excluded: their absence is already inside teammates' prior shares (which are
    measured over the games the teammates played), so counting them again would double count.
    """
    P = P.sort_values(["season", "team", "player_id", "week"]).copy()
    prev_gid = {}
    for (season, team), g in P[["season", "team", "week", "game_id"]].drop_duplicates().sort_values("week").groupby(["season", "team"]):
        gids = g.drop_duplicates("week").game_id.tolist()
        prev_gid.update({(season, team, b): a for a, b in zip(gids[:-1], gids[1:])})
    act = {(r.game_id, r.player_id): bool(r.active) for r in P.itertuples()}
    P["active_last"] = [act.get((prev_gid.get((r.season, r.team, r.game_id)), r.player_id), False) for r in P.itertuples()]
    newly_out = P[~P.active & P.active_last]
    vac = newly_out.groupby(["game_id", "team"]).prior_share.sum()
    P["vacated"] = [float(vac.get((g, t), 0.0)) for g, t in zip(P.game_id, P.team)]
    return P


def fit_ladder(P: pd.DataFrame, out: Path):
    """Baseline -> expanded models for target share (and yards), dev 2024-25, held-out 2026."""
    A = P[P.active & (P.team_tgts > 0)].copy()
    A["pv"] = A.prior_share * A.vacated
    A["pq"] = A.prior_share * A.q_flag
    A["pr"] = A.prior_share * A.returning
    A["ps"] = A.prior_share * A.short_week * A.q_flag
    A["pc"] = A.prior_share * A.compat
    dev, ev = A[A.season < 2026], A[A.season == 2026]
    specs = {"M0_baseline_usage": ["prior_share"],
             "M1_usage+alignment_route_proxy": ["prior_share", "compat", "pc"],
             "M3_usage+personnel": ["prior_share", "vacated", "pv"],
             "M4_usage+injury_recovery": ["prior_share", "q_flag", "pq", "returning", "pr", "ps"],
             "M5_full_interaction": ["prior_share", "compat", "pc", "vacated", "pv", "q_flag", "pq", "returning", "pr", "ps"]}
    res = {}
    base_err = None
    for name, cols in specs.items():
        Xd = np.column_stack([np.ones(len(dev))] + [dev[c].values for c in cols])
        b = R.ols(Xd, dev.share.values)
        Xe = np.column_stack([np.ones(len(ev))] + [ev[c].values for c in cols])
        pred = np.clip(Xe @ b, 0, 1)
        err_t = np.abs(pred * ev.team_tgts.values - ev.tgts.values)      # targets MAE given team targets
        if base_err is None:
            base_err = err_t
        lo, hi = R.paired_bootstrap_ci(base_err, err_t, ev.game_id.values)
        # dev-only fit diagnostics: coefficient SE by game-clustered bootstrap
        res[name] = {"features": cols, "coef": dict(zip(["const"] + cols, [round(float(x), 4) for x in b])),
                     "n_dev": int(len(dev)), "n_eval": int(len(ev)),
                     "eval_targets_mae": round(float(err_t.mean()), 4),
                     "delta_vs_M0": round(float(err_t.mean() - base_err.mean()), 4),
                     "delta_ci95": [round(lo, 4), round(hi, 4)], "improves_held_out": bool(hi < 0)}
    # coefficient uncertainty for the mechanism terms on dev (cluster bootstrap by game)
    rng = np.random.default_rng(11)
    cols = specs["M5_full_interaction"]
    g = dev.game_id.values
    ug = np.unique(g)
    idx = {x: np.where(g == x)[0] for x in ug}
    boots = []
    for _ in range(300):
        ii = np.concatenate([idx[x] for x in rng.choice(ug, len(ug))])
        d = dev.iloc[ii]
        boots.append(R.ols(np.column_stack([np.ones(len(d))] + [d[c].values for c in cols]), d.share.values))
    boots = np.array(boots)
    res["M5_coef_ci95_dev"] = {c: [round(float(np.percentile(boots[:, i + 1], 2.5)), 4), round(float(np.percentile(boots[:, i + 1], 97.5)), 4)]
                               for i, c in enumerate(cols)}
    (out / "model_ladder.json").write_text(R.dumps(res))
    return res


def pair_tests(P: pd.DataFrame, out: Path):
    """H1/H2/H7 on WR pairs: deeper WR vs shallower WR on the same team, both active."""
    W = P[(P.pos == "WR") & P.active & (P.prior_share >= 0.12)].copy()
    rows = []
    for gid, g in W.groupby(["game_id", "team"]):
        if len(g) < 2:
            continue
        g = g.sort_values("prior_share", ascending=False).head(2)
        a, b = (g.iloc[0], g.iloc[1]) if g.iloc[0].prior_adot >= g.iloc[1].prior_adot else (g.iloc[1], g.iloc[0])
        tot_t, tot_y = a.tgts + b.tgts, a.yds + b.yds
        rows.append(dict(season=a.season, game_id=a.game_id, team=a.team, deep=a.player_id, shallow=b.player_id,
                         x=a.compat - b.compat, prior_pair=a.prior_share / (a.prior_share + b.prior_share),
                         pair_tgt=a.tgts / tot_t if tot_t else np.nan, pair_yds=a.yds / tot_y if tot_y > 0 else np.nan,
                         ypt_gap=(a.yds / a.tgts if a.tgts else np.nan) - (b.yds / b.tgts if b.tgts else np.nan),
                         adot_gap=a.prior_adot - b.prior_adot, ylead_deep=int(a.yds > b.yds), tgts_a=a.tgts, tgts_b=b.tgts,
                         yds_a=a.yds, yds_b=b.yds))
    D = pd.DataFrame(rows)
    D.to_csv(out / "wr_pair_panel.csv", index=False)
    res = {}
    for outcome in ("pair_tgt", "pair_yds"):
        d = D.dropna(subset=[outcome])
        dev, ev = d[d.season < 2026], d[d.season == 2026]
        y = dev[outcome] - dev.prior_pair
        Xd = np.column_stack([np.ones(len(dev)), dev.x])
        b = R.ols(Xd, y.values)
        base = np.abs(ev[outcome] - ev.prior_pair).values
        mod = np.abs(ev[outcome] - np.clip(ev.prior_pair + b[0] + b[1] * ev.x, 0, 1)).values
        lo, hi = R.paired_bootstrap_ci(base, mod, ev.game_id.values)
        corr_dev = float(np.corrcoef(dev.x, y)[0, 1])
        corr_ev = float(np.corrcoef(ev.x, ev[outcome] - ev.prior_pair)[0, 1])
        res[outcome] = {"n_dev": int(len(dev)), "n_eval": int(len(ev)), "slope_dev": round(float(b[1]), 4),
                        "corr_dev": round(corr_dev, 4), "corr_eval": round(corr_ev, 4),
                        "mae_base_eval": round(float(base.mean()), 4), "mae_model_eval": round(float(mod.mean()), 4),
                        "delta_ci95": [round(lo, 4), round(hi, 4)], "improves_held_out": bool(hi < 0),
                        "sd_outcome_minus_prior": round(float((d[outcome] - d.prior_pair).std()), 4)}
    # H2 efficiency: YPT gap vs x (both >=3 targets)
    d = D[(D.tgts_a >= 3) & (D.tgts_b >= 3)].dropna(subset=["ypt_gap"])
    res["ypt_gap"] = {"n": int(len(d)), "corr_all": round(float(np.corrcoef(d.x, d.ypt_gap)[0, 1]), 4),
                      "corr_dev": round(float(np.corrcoef(d[d.season < 2026].x, d[d.season < 2026].ypt_gap)[0, 1]), 4),
                      "corr_eval": round(float(np.corrcoef(d[d.season == 2026].x, d[d.season == 2026].ypt_gap)[0, 1]), 4)}
    # H7 base rate of the seesaw: consecutive meetings of the same pair, how often the yardage leader flips
    D = D.sort_values(["deep", "shallow", "season", "game_id"])
    flips = []
    for _, g in D.groupby(["deep", "shallow", "season"]):
        v = g.ylead_deep.values
        flips += list((v[1:] != v[:-1]).astype(int))
    res["h7_yardage_leader_flip_rate"] = {"n_transitions": len(flips), "flip_rate": round(float(np.mean(flips)), 4)}
    close = D[(D.prior_pair > 0.4) & (D.prior_pair < 0.6)]
    flips = []
    for _, g in close.groupby(["deep", "shallow", "season"]):
        v = g.ylead_deep.values
        flips += list((v[1:] != v[:-1]).astype(int))
    res["h7_flip_rate_when_prior_shares_within_10pts"] = {"n_transitions": len(flips), "flip_rate": round(float(np.mean(flips)), 4) if flips else None}
    (out / "wr_pair_tests.json").write_text(R.dumps(res))
    return res, D


def blitz_test(P: pd.DataFrame, D: pd.DataFrame, targets_by_season: dict, out: Path):
    """Post-hoc hypothesis from wk11 (MIN blitzed on 73% of SF targets; Evans 109): does the deeper WR gain share
    against blitz-heavy defenses? Defense blitz rate on targets uses prior weeks only."""
    rate = {}
    for season, t in targets_by_season.items():
        if "n_blitzers" not in t:
            continue
        b = t.assign(bl=(t.n_blitzers.fillna(0) > 0).astype(float))
        for d, g in b.groupby("defteam"):
            for w in sorted(t.week.unique()):
                pr = g[g.week < w]
                if len(pr) >= 60:
                    rate[(season, d, w)] = float(pr.bl.mean())
    gm = P.drop_duplicates("game_id").set_index("game_id")[["season", "week"]]
    opp = P.drop_duplicates(["game_id", "team"]).set_index(["game_id", "team"]).opp
    D = D.copy()
    D["blitz"] = [rate.get((gm.season.get(g), opp.get((g, tm)), gm.week.get(g))) for g, tm in zip(D.game_id, D.team)]
    D = D.dropna(subset=["blitz", "pair_tgt"])
    D["y"] = D.pair_tgt - D.prior_pair
    res = {}
    for name, d in (("dev", D[D.season < 2026]), ("eval_2026", D[D.season == 2026])):
        hi = d[d.blitz >= d.blitz.quantile(0.75)]
        lo = d[d.blitz < d.blitz.quantile(0.75)]
        res[name] = {"n": int(len(d)), "corr_blitz_vs_deep_share_gain": round(float(np.corrcoef(d.blitz, d.y)[0, 1]), 4),
                     "deep_share_gain_top_quartile_blitz": round(float(hi.y.mean()), 4), "n_top": int(len(hi)),
                     "deep_share_gain_rest": round(float(lo.y.mean()), 4), "n_rest": int(len(lo))}
    (out / "blitz_test.json").write_text(R.dumps(res))
    return res


def personnel_tests(P: pd.DataFrame, out: Path):
    """H4: when a usual top receiver (prior share >= 0.15) is inactive, where does his share go?"""
    A = P[P.active & (P.team_tgts > 0)].copy()
    A["delta"] = A.share - A.prior_share
    A["gkey"] = A.game_id + "|" + A.team
    gm = A.groupby("gkey").vacated.first()
    big = gm[gm >= 0.15].index
    S = A[A["gkey"].isin(big)].copy()
    rank = S.groupby("gkey").prior_share.rank(ascending=False, method="first")
    S["role"] = np.select([(S.pos == "WR") & (rank <= 1), (S.pos == "WR"), S.pos == "TE", S.pos == "RB"], ["WR_top_remaining", "WR_other", "TE", "RB"], "other")
    agg = S.groupby("role").agg(n=("delta", "size"), mean_delta_share=("delta", "mean"), mean_prior=("prior_share", "mean")).reset_index()
    vac_mean = float(gm[big].mean())
    per_game = S.groupby("gkey").delta.sum()
    res = {"games_with_vacated_ge_0.15": int(len(big)), "mean_vacated": round(vac_mean, 4),
           "absorbed_by_tracked_receivers_mean": round(float(per_game.mean()), 4),
           "absorption_fraction": round(float(per_game.mean() / vac_mean), 4) if vac_mean else None,
           "by_role": agg.round(4).to_dict("records"),
           "note": "Share is of the team's targets in that game. Untracked receivers (prior share < 0.05 or < 3 prior active games) absorb the rest."}
    # team pass volume when a top receiver is out vs not (targets per game relative to team prior)
    tv = P.groupby(["game_id", "team"]).agg(team_tgts=("team_tgts", "first"), vac=("vacated", "first")).reset_index()
    tv["team_mean"] = tv.groupby("team").team_tgts.transform("mean")
    tv["rel"] = tv.team_tgts - tv.team_mean
    res["team_targets_rel_when_vacated_ge_0.15"] = round(float(tv[tv.vac >= 0.15].rel.mean()), 3)
    res["team_targets_rel_otherwise"] = round(float(tv[tv.vac < 0.15].rel.mean()), 3)
    (out / "personnel_tests.json").write_text(R.dumps(res))
    return res


def injury_tests(P: pd.DataFrame, out: Path):
    """H3: Questionable-and-played, returning from >= 2 missed games, and Q on a short week."""
    A = P[P.active & (P.prior_tgt_pg >= 4) & (P.team_tgts > 0)].copy()
    A["ratio_tgts"] = A.share / A.prior_share
    A["yds_rel"] = A.yds - A.prior_tgt_pg * A.prior_ypt
    out_rows = {}
    for label, mask in {"no_designation": A.q_flag == 0, "questionable_played": A.q_flag == 1,
                        "q_and_limited_or_dnp_practice": (A.q_flag == 1) & (A.limited_practice == 1),
                        "returning_after_2plus_missed": A.returning == 1,
                        "q_on_short_week_le5_days": (A.q_flag == 1) & (A.short_week == 1),
                        "no_q_short_week": (A.q_flag == 0) & (A.short_week == 1)}.items():
        x = A[mask]
        if len(x) == 0:
            out_rows[label] = {"n": 0}
            continue
        se = x.yds_rel.std() / np.sqrt(len(x)) if len(x) > 1 else np.nan
        out_rows[label] = {"n": int(len(x)), "share_ratio_mean": round(float(x.ratio_tgts.mean()), 3),
                           "yds_vs_prior_expectation": round(float(x.yds_rel.mean()), 2),
                           "yds_ci95": [round(float(x.yds_rel.mean() - 1.96 * se), 2), round(float(x.yds_rel.mean() + 1.96 * se), 2)] if se == se else None}
    (out / "injury_tests.json").write_text(R.dumps(out_rows))
    return out_rows


# --------------------------------------------------------------------------------------------- SF specifics
def sf_decomposition(t26, out):
    """Allocation vs conversion for Evans and Samuel in shared games, and explosive dependency."""
    rows = []
    for wk in (11, 12, 14):
        gid = SF_GAMES[wk]
        for pid in (EVANS, SAMUEL):
            prior = t26[(t26.receiver_player_id == pid) & (t26.week < wk)]
            cur = t26[(t26.game_id == gid) & (t26.receiver_player_id == pid)]
            exp_ypt = float(prior.yds.mean())
            comp = cur[cur.complete_pass == 1]
            rows.append(dict(week=wk, player=FOCUS[pid], targets=len(cur), prior_ypt=round(exp_ypt, 2),
                             expected_yds_from_targets=round(len(cur) * exp_ypt, 1), actual_yds=float(cur.yds.sum()),
                             conversion_residual=round(float(cur.yds.sum()) - len(cur) * exp_ypt, 1),
                             longest=float(comp.yds.max()) if len(comp) else 0.0,
                             catchable=int(cur.is_catchable_ball.fillna(False).astype(bool).sum()),
                             first_read=int(cur.read_thrown.astype(str).eq("1").sum()),
                             designed=int(cur.read_thrown.astype(str).eq("DES").sum()),
                             passer=",".join(sorted(cur.passer_player_name.dropna().unique()))))
    D = pd.DataFrame(rows)
    D.to_csv(out / "sf_allocation_vs_conversion.csv", index=False)
    # explosive dependency 2026 season (focus players)
    ex = []
    for pid, nm in FOCUS.items():
        x = t26[(t26.receiver_player_id == pid) & (t26.posteam == "SF")]
        gsum = x.groupby("game_id").yds.agg(["sum", "max"])
        ex.append(dict(player=nm, games=int(len(gsum)), yds=float(x.yds.sum()),
                       share_of_yds_from_longest_rec_per_game=round(float(gsum["max"].sum() / max(gsum["sum"].sum(), 1)), 3),
                       explosive_rec_20plus=int((x.yds >= 20).sum()), targets=int(len(x)),
                       median_game_yds=float(gsum["sum"].median()), mean_game_yds=round(float(gsum["sum"].mean()), 1)))
    pd.DataFrame(ex).to_csv(out / "explosive_dependency.csv", index=False)
    # Purdy vs Jones, and coverage-structure proxies (blitz) per receiver
    q = t26[(t26.posteam == "SF") & t26.receiver_player_id.isin(FOCUS)]
    q = q.assign(player=q.receiver_player_id.map(FOCUS), blitz=q.n_blitzers.fillna(0) > 0,
                 pressured=(q.qb_hit == 1) | q.is_qb_out_of_pocket.fillna(False).astype(bool))
    qb = []
    for (passer, nm), g in q.groupby(["passer_player_name", "player"]):
        tot = len(q[q.passer_player_name == passer])
        qb.append(dict(passer=passer, player=nm, targets=len(g), share_of_focus_targets=round(len(g) / tot, 3),
                       first_read=int(g.read_thrown.astype(str).eq("1").sum()), ypt=round(float(g.yds.mean()), 2)))
    sit = []
    for nm, g in q[q.passer_player_name == "B.Purdy"].groupby("player"):
        tot = q[q.passer_player_name == "B.Purdy"]
        sit.append(dict(player=nm,
                        share_vs_blitz=round(len(g[g.blitz]) / max(tot.blitz.sum(), 1), 3),
                        share_no_blitz=round(len(g[~g.blitz]) / max((~tot.blitz).sum(), 1), 3),
                        share_pressured_or_moved=round(len(g[g.pressured]) / max(tot.pressured.sum(), 1), 3),
                        share_clean=round(len(g[~g.pressured]) / max((~tot.pressured).sum(), 1), 3),
                        share_deep=round(len(g[g.depth == "deep"]) / max((tot.depth == "deep").sum(), 1), 3),
                        share_red_zone=round(len(g[g.yardline_100 <= 20]) / max((tot.yardline_100 <= 20).sum(), 1), 3),
                        share_third_down=round(len(g[g.down == 3]) / max((tot.down == 3).sum(), 1), 3),
                        n_blitz=int(g.blitz.sum()), n_pressured=int(g.pressured.sum())))
    (out / "qb_targeting.json").write_text(R.dumps({"by_passer": qb, "purdy_situational_share_among_focus_5": sit,
                                                    "note": "Shares are among targets to these five players. Pressure = QB hit or FTN out-of-pocket (proxy; no 2026 play-level pressure). No coverage shell per play exists for 2026."}))
    return D


def first15(p26, out):
    """First-15 offensive plays (script) and first-quarter targets, per SF game."""
    rows = []
    for wk, gid in SF_GAMES.items():
        pl = p26[(p26.game_id == gid) & (p26.posteam == "SF") & p26.play_type.isin(["pass", "run"])].sort_values("play_id").head(15)
        tg = pl[pl.receiver_player_id.notna() & (pl.pass_attempt == 1)]
        rush = pl[pl.rush_attempt == 1]
        d = {"week": wk, "opp": OPP[wk], "plays": len(pl), "passes": int((pl.pass_attempt == 1).sum())}
        for pid, nm in FOCUS.items():
            d[f"{nm}_tgts"] = int((tg.receiver_player_id == pid).sum())
            d[f"{nm}_rush"] = int((rush.rusher_player_id == pid).sum())
        rows.append(d)
    pd.DataFrame(rows).to_csv(out / "first15_script.csv", index=False)


def lac_comparables(t26, out):
    """Every receiver who faced LAC in 2026 with his archetype (prior to that game) vs his own baseline."""
    rows = []
    for gid, g in t26[t26.defteam == "LAC"].groupby("game_id"):
        wk = int(g.week.iloc[0])
        team_t = len(g)
        for rid, r in g.groupby("receiver_player_id"):
            mix = R.receiver_mix(t26, rid, wk, 2026)
            pos = r.pos.iloc[0]
            prior = t26[(t26.receiver_player_id == rid) & (t26.week < wk)]
            pg = prior.groupby("game_id").yds.sum()
            rows.append(dict(week=wk, offense=r.posteam.iloc[0], player=r.receiver_player_name.iloc[0], pos=pos,
                             archetype=R.archetype(mix, pos), prior_adot=mix.get("adot"), targets=len(r),
                             share=round(len(r) / team_t, 3), yds=float(r.yds.sum()),
                             prior_yds_pg=round(float(pg.mean()), 1) if len(pg) else None,
                             yds_vs_own_avg=round(float(r.yds.sum() - pg.mean()), 1) if len(pg) >= 3 else None))
    D = pd.DataFrame(rows)
    D.to_csv(out / "lac_opponent_receivers.csv", index=False)
    agg = D.dropna(subset=["yds_vs_own_avg"]).groupby("archetype").agg(n=("yds", "size"), mean_vs_own=("yds_vs_own_avg", "mean"),
                                                                        sd=("yds_vs_own_avg", "std")).round(1).reset_index()
    agg.to_csv(out / "lac_by_archetype.csv", index=False)
    # last-5 vs earlier
    D["window"] = np.where(D.week >= sorted(D.week.unique())[-5], "last5", "wk1_earlier")
    agg2 = D.dropna(subset=["yds_vs_own_avg"]).groupby(["window", "pos"]).agg(n=("yds", "size"), mean_vs_own=("yds_vs_own_avg", "mean")).round(1).reset_index()
    agg2.to_csv(out / "lac_window_by_pos.csv", index=False)
    return D, agg


def sf_profiles(t26, out):
    prof = {}
    for pid, nm in FOCUS.items():
        m = R.receiver_mix(t26, pid, 15, 2026)
        pos = t26[t26.receiver_player_id == pid].pos.iloc[0]
        prof[nm] = {**{k: v for k, v in m.items() if k != "w"}, "archetype": R.archetype(m, pos), "pos": pos,
                    "compat_vs_LAC_season": R.compatibility(m, R.defense_cells(t26, "LAC", 15)),
                    "compat_vs_LAC_last5": R.compatibility(m, R.defense_cells(t26, "LAC", 15, 5))}
    (out / "sf_receiver_profiles_wk15.json").write_text(R.dumps(prof))
    return prof


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(HERE / "out"))
    ap.add_argument("--skip-league", action="store_true")
    ap.add_argument("--from-panel", action="store_true", help="reuse out/league_panel.parquet (pregame features already built)")
    a = ap.parse_args(argv)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    p26 = R.load_pbp(2026)
    t26 = R.targets(2026, p26)
    L, rp = phase1(t26, p26, out)
    print("reconciliation: gamebook", rp["gamebook_checked"], "mismatch", len(rp["gamebook_mismatch"]),
          "| screenshots", rp["screenshot_checked"], "mismatch", len(rp["screenshot_mismatch"]))
    M, prof = phase3_4(t26, out)
    print(M.to_string())
    sf_decomposition(t26, out)
    first15(p26, out)
    lac_comparables(t26, out)
    sf_profiles(t26, out)
    if a.skip_league:
        return 0
    if a.from_panel:
        P = fresh_vacated(pd.read_parquet(out / "league_panel.parquet"))
    else:
        panels = []
        for s in (2024, 2025, 2026):
            t = t26 if s == 2026 else R.targets(s)
            P = build_panel(s, t)
            panels.append(P)
            print(s, "panel", len(P))
        P = pd.concat(panels, ignore_index=True)
        P.to_parquet(out / "league_panel.parquet", index=False)
    print(json.dumps(fit_ladder(P, out), indent=1))
    pt, D = pair_tests(P, out)
    print(json.dumps(pt, indent=1))
    print(json.dumps(blitz_test(P, D, {2024: R.targets(2024), 2025: R.targets(2025), 2026: t26}, out), indent=1))
    print(json.dumps(personnel_tests(P, out), indent=1))
    print(json.dumps(injury_tests(P, out), indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
