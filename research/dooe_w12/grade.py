"""Grade the Week 12 ten-game slate (development case study, NOT a holdout) and run the oracle decomposition.

Predictions (all frozen pregame or re-executed from frozen pregame inputs):
  mc, gr     frozen sim_v7 JSONs (inactives / late runs); team draws recovered in frozen_team_volume.json
  sp         committed spatial run (runs/spatial_slate_2026-11-29); team draws in sp_team_volume.json
  V3, V4     DOOE slate run (runs/dooe_w12/slate) + per-trial arrays for CRPS and oracles
Actuals: nflverse pbp (9 games) and the ESPN summary (LV_CLE), DOOE counting definitions.

Oracle runs (O1-O5) are DIAGNOSTIC: they condition the V4 predictive draws on actual values by rejection
(tolerance widened until >= MIN_N trials), so they never enter predictive scores.

    PYTHONPATH=. python research/dooe_w12/grade.py --slate runs/dooe_w12/slate --trials /tmp/claude-0/dooe_w12_trials \
        --out runs/dooe_w12
"""
import argparse, json, os, re, unicodedata
import numpy as np, pandas as pd

from engines.dooe import data as D, espn as ES
from engines.spatial import data as SD
from engines.spatial.slate import frozen_games
from research.dooe_w12.diagnostic import W12, actuals

FROZEN = "/mnt/project-files/slate-2026-11-29-inactives/sim_v7_slate"
LATE = "/mnt/project-files/slate-2026-11-29-late/sim_v7_slate"
TEAM_M = ("possessions", "plays", "plays_per_poss", "top_sec", "targets", "pass_att", "dropbacks", "sacks", "scrambles",
          "designed", "third_att", "third_conv", "rz_poss", "off_td")
MIN_N = 400


def crps(x, y):
    x = np.sort(np.asarray(x, float))
    n = len(x)
    return float(np.abs(x - y).mean() - (2 * np.arange(1, n + 1) - n - 1) @ x / (n * n))


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", s)
    return re.sub(r"[^a-z]", "", s)


def player_actuals():
    T, R = SD.targets(), SD.rushes()
    S = SD.scrambles()
    rows = {}
    for g in W12:
        t, r = T[T.game_id == g], R[R.game_id == g]
        if len(t):
            for pid, x in t.groupby("receiver_player_id"):
                rows.setdefault((g, pid), {}).update(targets=len(x), receptions=int(x.cmp.sum()), rec_yds=float(x.yds.sum()),
                                                     rec_td=int(x.td.sum()))
            for pid, x in r.groupby("rusher_player_id"):
                rows.setdefault((g, pid), {}).update(carries=len(x), rush_yds=float(x.yds.sum()), rush_td=int(x.td.sum()))
            s = S[S.game_id == g]
            for pid, x in s.groupby("rusher_player_id"):
                rows.setdefault((g, pid), {}).update(scrambles=len(x), scr_yds=float(x.rushing_yards.fillna(0).sum()))
        else:   # ESPN box (LV_CLE): official CAR includes scrambles/kneels -> QB designed carries from plays
            j = ES.load(g)
            box = ES.player_box(j)
            ros = SD.roster_2026()
            ros = ros[ros.week == ros.week.max()]
            nm = {}
            for tm in box.team.unique():
                rr = ros[ros.team == tm]
                nm.update({(tm, norm(n)): pid for n, pid in zip(rr.full_name, rr.gsis_id)})
            pl = ES.plays(j)
            for b in box.itertuples(index=False):
                pid = nm.get((b.team, norm(b.name)))
                if pid is None:
                    continue
                d = rows.setdefault((g, pid), {})
                d.update(targets=int(b.targets), receptions=int(b.rec), rec_yds=float(b.rec_yds), rec_td=int(b.rec_td),
                         carries_official=int(b.car_official), rush_yds_official=float(b.rush_yds_official),
                         rush_td=int(b.rush_td), source="espn_box")
                ab = b.name.split()[0][0] + "." + b.name.split()[-1]
                mine = pl[pl.text.str.startswith(ab) | pl.text.str.contains(" " + re.escape(ab) + " ", regex=True)]
                sc = mine[mine.scr]
                kn = mine[mine.kneel]
                d["carries"] = int(b.car_official) - len(sc) - len(kn)
                d["rush_yds"] = float(b.rush_yds_official) - float(sc.yards.sum()) - float(kn.yards.sum())
                d["scrambles"] = len(sc)
    return rows


def _u(fz, pid, market, method):
    for r in fz.get("unconditional_records", []):
        if r.get("player_id") == pid and r["market"] == market and r["method"] == method:
            return r["distribution"]
    return None


def cond(mask_fn, max_tol=40):
    for tol in range(0, max_tol + 1):
        m = mask_fn(tol)
        if m.sum() >= MIN_N:
            return m, tol
    return m, max_tol


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--slate", required=True)
    ap.add_argument("--trials", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    A = actuals()
    fzv = json.load(open(os.path.join(a.out, "frozen_team_volume.json")))
    spv = json.load(open(os.path.join(a.out, "sp_team_volume.json")))
    PA = player_actuals()
    names = SD.player_names()
    team_rows, player_rows, oracle_rows, team_oracle = [], [], [], []
    for gid, path in frozen_games(FROZEN, LATE).items():
        fz = json.load(open(path))
        doc = json.load(open(os.path.join(a.slate, f"{gid}.dooe.json")))
        rc = doc["meta"]
        home, away = rc["home"], rc["away"]
        tr = {vn: np.load(os.path.join(a.trials, f"{gid}.{vn}.npz")) for vn in ("V3_dynamic", "V4_full")}
        for tm in (home, away):
            act = A.loc[tm]
            act_pp = act.plays / max(act.possessions, 1)
            row = dict(game_id=gid, team=tm, source=act.source, graded=True)
            for m in TEAM_M:
                y = float(act_pp if m == "plays_per_poss" else act[m])
                row[f"{m}_actual"] = y
                for vn, z in tr.items():
                    x = z[f"{tm}|{m}"] if m != "plays_per_poss" else z[f"{tm}|plays"] / np.clip(z[f"{tm}|possessions"], 1, None)
                    x = np.asarray(x, float)
                    row[f"{m}_{vn}_mean"] = float(x.mean())
                    row[f"{m}_{vn}_p10"] = float(np.quantile(x, .1))
                    row[f"{m}_{vn}_p50"] = float(np.median(x))
                    row[f"{m}_{vn}_p90"] = float(np.quantile(x, .9))
                    row[f"{m}_{vn}_crps"] = crps(x[::5], y)
            mc = fzv[gid]["teams"][tm]["mc"]
            row.update(targets_mc_mean=mc["team_targets"]["mean_mixture"], designed_mc_mean=mc["team_designed"]["mean_mixture"],
                       dropbacks_mc_proxy=mc["team_dropbacks"]["mean_mixture"], scrambles_mc_mean=mc["team_scrambles"]["mean_mixture"],
                       pass_att_gr_mean=fzv[gid]["teams"][tm]["gr"]["qb_att"]["mean_mixture"],
                       targets_sp_mean=spv[gid]["teams"][tm]["N_pass"]["mean"], designed_sp_mean=spv[gid]["teams"][tm]["N_rush"]["mean"],
                       scrambles_sp_mean=spv[gid]["teams"][tm]["scr"]["mean"])
            team_rows.append(row)
            # team-level oracles for targets (V4): given actual plays, given actual dropbacks
            z = tr["V4_full"]
            x_t = z[f"{tm}|targets"]
            for lab, fn in (("U", lambda tol: np.ones(len(x_t), bool)),
                            ("O1_plays", lambda tol: np.abs(z[f"{tm}|plays"] - act.plays) <= tol),
                            ("O2_dropbacks_designed", lambda tol: (np.abs(z[f"{tm}|dropbacks"] - act.dropbacks) <= tol) &
                             (np.abs(z[f"{tm}|designed"] - act.designed) <= tol))):
                m, tol = cond(fn)
                team_oracle.append(dict(game_id=gid, team=tm, level=lab, tol=tol, n=int(m.sum()), y=float(act.targets),
                                        p50=float(np.median(x_t[m])), mean=float(x_t[m].mean()), crps=crps(x_t[m][::max(1, m.sum() // 5000)], act.targets),
                                        p_cond=float(m.mean())))
            # ---------------- players
            recs = {(r["player_id"], r["market"], r["method"]): r["distribution"] for r in doc["records"]
                    if r["scenario"] == "unconditional" and r.get("player_id") and r["team"] == tm}
            sp_doc = json.load(open(f"runs/spatial_slate_2026-11-29/{gid}.sp.json"))
            sp_rec = {(r["player_id"], r["market"]): r["distribution"] for r in sp_doc["records"]
                      if r["mode"] == "matchup" and r["scenario"] == "unconditional" and r["team"] == tm}
            plist = [str(p) for p in z[f"{tm}|players"]][:-1]
            rlist = [str(p) for p in z[f"{tm}|rushers"]][:-1]
            mc_ids = {p["gsis"] for p in fz["meta"]["players"].get(tm, [])}
            ids = sorted(set(plist) | set(rlist) | mc_ids)
            # actual scripts for the oracle
            fm = float(A.loc[tm, "final_margin"]) if np.isfinite(A.loc[tm, "final_margin"]) else None
            for pid in ids:
                ya = PA.get((gid, pid), {})
                row = dict(game_id=gid, team=tm, player_id=pid, player=names.get(pid, pid),
                           pos=SD.positions().get(pid), in_dooe=pid in plist or pid in rlist, in_mc=pid in mc_ids,
                           in_sp=any(k[0] == pid for k in sp_rec))
                for m_out, m_mc, m_sp, m_do in (("targets", "targets", "targets", "targets"), ("receptions", "receptions", "receptions", "receptions"),
                                                ("rec_yds", "rec_yds", "rec_yds", "rec_yds"), ("carries", "rush_att", "rush_att", "rush_att"),
                                                ("rush_yds", "rush_yds", "rush_yds", "rush_yds")):
                    y = ya.get(m_out, 0.0)
                    row[f"{m_out}_actual"] = float(y)
                    for meth in ("mc", "gr"):
                        d = _u(fz, pid, m_mc, meth)
                        row[f"{m_out}_{meth}_mean"] = d["mean"] if d else np.nan
                        row[f"{m_out}_{meth}_p50"] = d["median"] if d else np.nan
                    d = sp_rec.get((pid, m_sp))
                    row[f"{m_out}_sp_mean"] = d["mean"] if d else np.nan
                    row[f"{m_out}_sp_p50"] = d["p50"] if d else np.nan
                    for vn in ("V3_dynamic", "V4_full"):
                        d = recs.get((pid, m_do, vn))
                        row[f"{m_out}_{vn}_mean"] = d["mean"] if d else np.nan
                        row[f"{m_out}_{vn}_p50"] = d["p50"] if d else np.nan
                player_rows.append(row)
                # ---------------- oracle chain (V4), receivers and rushers separately
                for kind in ("rec", "rush"):
                    if kind == "rec" and pid in plist:
                        i = plist.index(pid)
                        vol, yv = z[f"{tm}|p_targets"][:, i], z[f"{tm}|p_rec_yds"][:, i]
                        conv_ = z[f"{tm}|p_rec"][:, i]
                        a_vol, a_y, a_conv = ya.get("targets", 0), ya.get("rec_yds", 0.0), ya.get("receptions", 0)
                        team_vol, a_team_vol = z[f"{tm}|targets"], act.targets
                    elif kind == "rush" and pid in rlist and pid != rc["inputs"][tm]["qb"]:
                        j = rlist.index(pid)
                        vol, yv = z[f"{tm}|p_carries"][:, j], z[f"{tm}|p_rush_yds"][:, j]
                        conv_ = None
                        a_vol, a_y, a_conv = ya.get("carries", 0), ya.get("rush_yds", 0.0), None
                        team_vol, a_team_vol = z[f"{tm}|designed"], act.designed
                    else:
                        continue
                    mt = (z[f"{home}|points"] - z[f"{away}|points"]) * (1 if tm == home else -1)
                    scr = np.where(mt <= -8, 0, np.where(mt >= 8, 2, 1))
                    a_scr = None if fm is None else (0 if fm <= -8 else 2 if fm >= 8 else 1)
                    levels = [("U", lambda tol: np.ones(len(yv), bool)),
                              ("OS_script", lambda tol: scr == a_scr),
                              ("O1_plays", lambda tol: np.abs(z[f"{tm}|plays"] - act.plays) <= tol),
                              ("O2_db_designed", lambda tol: (np.abs(z[f"{tm}|plays"] - act.plays) <= tol) &
                               (np.abs(z[f"{tm}|dropbacks"] - act.dropbacks) <= tol) & (np.abs(z[f"{tm}|designed"] - act.designed) <= tol)),
                              ("O3_team_volume", lambda tol: (np.abs(z[f"{tm}|dropbacks"] - act.dropbacks) <= tol) &
                               (np.abs(z[f"{tm}|designed"] - act.designed) <= tol) & (np.abs(team_vol - a_team_vol) <= tol)),
                              ("O4_player_opportunity", lambda tol: (np.abs(team_vol - a_team_vol) <= tol) & (np.abs(vol - a_vol) <= tol // 3)),
                              ]
                    if conv_ is not None:
                        levels.append(("O5_conversion", lambda tol: (np.abs(vol - a_vol) <= tol // 3) & (np.abs(conv_ - a_conv) <= tol // 3)))
                    alone = {"A3_team_volume_only": lambda tol: np.abs(team_vol - a_team_vol) <= tol,
                             "A4_player_opportunity_only": lambda tol: np.abs(vol - a_vol) <= tol // 3}
                    for lab, fn in levels + list(alone.items()):
                        if lab == "OS_script" and a_scr is None:
                            continue
                        m, tol = cond(fn, 60)
                        if m.sum() == 0:
                            oracle_rows.append(dict(game_id=gid, team=tm, player_id=pid, player=names.get(pid, pid), kind=kind,
                                                    level=lab, n=0, tol=tol, y=a_y, vol_actual=a_vol))
                            continue
                        x = yv[m]
                        oracle_rows.append(dict(game_id=gid, team=tm, player_id=pid, player=names.get(pid, pid), kind=kind,
                                                level=lab, n=int(m.sum()), tol=tol, p_cond=float(m.mean()), y=a_y, vol_actual=a_vol,
                                                p50=float(np.median(x)), mean=float(x.mean()), abs_err_p50=float(abs(np.median(x) - a_y)),
                                                crps=crps(x[::max(1, len(x) // 5000)], a_y),
                                                vol_p50=float(np.median(vol[m]))))
    os.makedirs(a.out, exist_ok=True)
    T = pd.DataFrame(team_rows)
    Pp = pd.DataFrame(player_rows)
    O = pd.DataFrame(oracle_rows)
    TO = pd.DataFrame(team_oracle)
    T.to_csv(os.path.join(a.out, "w12_team_table.csv"), index=False)
    Pp.to_csv(os.path.join(a.out, "w12_player_table.csv"), index=False)
    O.to_csv(os.path.join(a.out, "w12_oracle_players.csv"), index=False)
    TO.to_csv(os.path.join(a.out, "w12_oracle_team_targets.csv"), index=False)
    # ---------------- summaries
    S = {"n_offenses_graded": int(len(T)), "ungraded": [], "team": {}, "player": {}, "oracle": {}}
    for m in TEAM_M:
        y = T[f"{m}_actual"]
        d = {}
        for vn in ("V3_dynamic", "V4_full"):
            d[vn] = dict(mae_p50=float((T[f"{m}_{vn}_p50"] - y).abs().mean()), bias_mean=float((T[f"{m}_{vn}_mean"] - y).mean()),
                         crps=float(T[f"{m}_{vn}_crps"].mean()),
                         cov80=float(((y >= T[f"{m}_{vn}_p10"]) & (y <= T[f"{m}_{vn}_p90"])).mean()))
        for meth, col in (("mc", f"{m}_mc_mean"), ("sp", f"{m}_sp_mean"), ("gr", f"{m}_gr_mean")):
            if col in T:
                d[meth] = dict(mae_mean=float((T[col] - y).abs().mean()), bias_mean=float((T[col] - y).mean()))
        if m == "pass_att":
            d["gr"] = dict(mae_mean=float((T.pass_att_gr_mean - y).abs().mean()), bias_mean=float((T.pass_att_gr_mean - y).mean()))
        if m == "dropbacks":
            d["mc_proxy(PA0, sacks not modelled)"] = dict(mae_mean=float((T.dropbacks_mc_proxy - y).abs().mean()),
                                                         bias_mean=float((T.dropbacks_mc_proxy - y).mean()))
        S["team"][m] = d
    for m in ("targets", "receptions", "rec_yds", "carries", "rush_yds"):
        d = {}
        for meth in ("mc", "gr", "sp", "V3_dynamic", "V4_full"):
            sub = Pp[Pp[f"{m}_{meth}_p50"].notna()]
            if m in ("carries", "rush_yds"):
                sub = sub[sub.pos.isin(["RB", "FB"])]
            else:
                sub = sub[sub.pos.isin(["WR", "TE", "RB", "FB"])]
            d[meth] = dict(n=int(len(sub)), mae_p50=float((sub[f"{m}_{meth}_p50"] - sub[f"{m}_actual"]).abs().mean()),
                           bias_mean=float((sub[f"{m}_{meth}_mean"] - sub[f"{m}_actual"]).mean()))
        # common set: players every method projects
        cs = Pp.dropna(subset=[f"{m}_{meth}_p50" for meth in ("mc", "gr", "sp", "V4_full")])
        cs = cs[cs.pos.isin(["RB", "FB"])] if m in ("carries", "rush_yds") else cs[cs.pos.isin(["WR", "TE", "RB", "FB"])]
        d["common_set"] = {meth: dict(n=int(len(cs)), mae_p50=float((cs[f"{m}_{meth}_p50"] - cs[f"{m}_actual"]).abs().mean()),
                                      bias_mean=float((cs[f"{m}_{meth}_mean"] - cs[f"{m}_actual"]).mean()))
                           for meth in ("mc", "gr", "sp", "V3_dynamic", "V4_full")}
        S["player"][m] = d
    if len(O):
        for kind, g in O.groupby("kind"):
            S["oracle"][kind] = g.groupby("level").agg(n_players=("player_id", "nunique"), mean_abs_err_p50=("abs_err_p50", "mean"),
                                                        mean_crps=("crps", "mean"), median_tol=("tol", "median")).round(3).to_dict("index")
    S["oracle_team_targets"] = TO.groupby("level").apply(lambda d: pd.Series(dict(mae_p50=float((d.p50 - d.y).abs().mean()),
                                                                                    crps=float(d.crps.mean()))), include_groups=False).to_dict("index")
    json.dump(S, open(os.path.join(a.out, "w12_summary.json"), "w"), indent=1, default=float)
    print(json.dumps(S, indent=1, default=float)[:6000])


if __name__ == "__main__":
    main()
