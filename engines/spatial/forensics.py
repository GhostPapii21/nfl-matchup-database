"""Week 12 (2026-11-29) forensic decomposition for named players. DEVELOPMENT CASE STUDIES, not a holdout.

Inputs: frozen pregame sim_v7 JSONs (inactives / late runs in /mnt/project-files), the spatial "sp" slate run,
official final play-by-play (nflverse pbp 2026 w1-12 pulled 2026-11-30T02:30Z), snap counts.

For each player the receiving-yards miss is split multiplicatively (log scale, exact identity):
    yds = N_team_targets x target_share x yards_per_target
    log(actual/proj) = log(N_a/N_p) + log(s_a/s_p) + log(ypt_a/ypt_p)   -> volume / allocation / conversion
and the same for rushing with team designed carries. Projected components come from the frozen sim_v7 MC
medians (team = QB pass_att), so they are approximate (medians do not multiply exactly); the sp run gives means.

Only VERIFIED observations come from pbp/snaps. Coverage, blitz, pressure origin and blocker losses are NOT
inferred from ordinary play-by-play; FTN charted fields (catchable/contested/drop/first read) are reported where
present and labelled as charting.

    python -m engines.spatial.forensics --sp runs/spatial_slate_2026-11-29 --out runs/spatial_forensics_w12
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
import pandas as pd

from . import data as D
from .slate import frozen_games

PLAYERS = ["00-0036900", "00-0034829", "00-0038597", "00-0037744", "00-0026300", "00-0031588", "00-0040242",
           "00-0036875", "00-0040666", "00-0038543", "00-0041438", "00-0040198", "00-0032764", "00-0034975",
           "00-0036554", "00-0039337", "00-0041042", "00-0037838", "00-0035719"]
ARI_RBS = ["00-0037157", "00-0037263", "00-0038397"]
W12 = "2026-11-29"


def _u(fz, pid, market, method="mc"):
    for r in fz.get("unconditional_records", []):
        if r.get("player_id") == pid and r["market"] == market and r["method"] == method:
            return r["distribution"]
    return None


def _sp(sp_recs, pid, market):
    for r in sp_recs:
        if r["player_id"] == pid and r["market"] == market and r["mode"] == "matchup" and r["scenario"] == "unconditional":
            return r["distribution"]
    return None


def player_row(pid, gid, fz, sp_recs, T, Tf, R, S, snaps, names, census_reason):
    g = fz["meta"]["game"]
    home, away = g["home"], g["away"]
    ros = D.roster_2026()
    team = ros.loc[(ros.gsis_id == pid) & (ros.week == 12), "team"]
    team = team.iloc[0] if len(team) else None
    opp = away if team == home else home
    tg = T[(T.game_id == gid) & (T.posteam == team)]
    pt = tg[tg.receiver_player_id == pid]
    rs = R[(R.game_id == gid) & (R.posteam == team)]
    pr = rs[rs.rusher_player_id == pid]
    sn = snaps[(snaps.game_id == gid) & (snaps.gsis_id == pid)]
    modeled = pid in {p["gsis"] for p in fz["meta"]["players"].get(team, [])}
    excluded = pid in set(g.get("exclude", []))
    qb_listed = g.get("starter_qbs", {}).get(team)
    qb_actual = tg.passer_player_id.value_counts()
    qb_actual_name = [f"{names.get(q, q)} ({n})" for q, n in qb_actual.items()]
    # projected team volume from the frozen MC: the listed QB's pass_att median
    qb_id = next((p["gsis"] for p in fz["meta"]["players"].get(team, []) if p.get("role") == "QB"), None)
    pa = _u(fz, qb_id, "pass_att") if qb_id else None
    proj = {m: _u(fz, pid, m) for m in ("targets", "receptions", "rec_yds", "rush_att", "rush_yds", "anytime_td")}
    projg = {m: _u(fz, pid, m, "gr") for m in ("targets", "rec_yds", "rush_att", "rush_yds")}
    sp = {m: _sp(sp_recs, pid, m) for m in ("targets", "receptions", "rec_yds", "rush_att", "rush_yds", "rec_explosive_20plus")}
    act = dict(targets=int(len(pt)), receptions=int(pt.cmp.sum()), rec_yds=float(pt.yds.sum()), rec_td=int(pt.td.sum()),
               carries=int(len(pr)), rush_yds=float(pr.yds.sum()), rush_td=int(pr.td.sum()),
               team_targets=int(len(tg)), team_designed_rushes=int(len(rs)),
               team_dropbacks=int(len(S[(S.game_id == gid) & (S.posteam == team)])),
               target_share=float(len(pt) / max(len(tg), 1)), carry_share=float(len(pr) / max(len(rs), 1)),
               snap_pct=float(sn.offense_pct.iloc[0]) if len(sn) else None,
               rec_20plus=int((pt.yds >= 20).sum()), rush_10plus=int((pr.yds >= 10).sum()),
               longest_rec=float(pt.yds.max()) if len(pt) else 0.0, longest_rush=float(pr.yds.max()) if len(pr) else 0.0,
               zones_targeted=pt.zone.map(lambda z: ["L0", "M0", "R0", "L1", "M1", "R1", "L2", "M2", "R2", "L3", "M3", "R3", "UNK"][z]).value_counts().to_dict(),
               air_yards=float(pt.air.fillna(0).sum()), yac=float(np.nansum(pt.yac)))
    f = Tf[(Tf.game_id == gid) & (Tf.receiver_player_id == pid)]
    if len(f) and f.is_catchable_ball.notna().any():
        act["ftn_charting"] = dict(catchable=int((f.is_catchable_ball == True).sum()),
                                   uncatchable=int((f.is_catchable_ball == False).sum()),
                                   contested=int((f.is_contested_ball == True).sum()), drops=int((f.is_drop == True).sum()),
                                   first_read=int((f.read_thrown.astype(str) == "1").sum()))
    # team-level FTN for the QB (pressure is NOT charted; FTN gives blitzers/pass rushers and out-of-pocket)
    tf = Tf[(Tf.game_id == gid) & (Tf.posteam == team)]
    team_ftn = None
    if len(tf) and tf.is_catchable_ball.notna().any():
        team_ftn = dict(catchable_rate=float((tf.is_catchable_ball == True).mean()),
                        avg_blitzers=float(pd.to_numeric(tf.n_blitzers, errors="coerce").mean()),
                        out_of_pocket_rate=float((tf.is_qb_out_of_pocket == True).mean()))
    # decomposition (receiving)
    dec = None
    if proj["targets"] and proj["rec_yds"] and pa and act["team_targets"] > 0:
        Np = 0.96 * pa["median"]  # targetable share of pass attempts (2024-26 league ratio 0.96)
        sp_ = max(proj["targets"]["mean"], 0.05) / max(Np, 1)
        ypt_p = proj["rec_yds"]["mean"] / max(proj["targets"]["mean"], 0.05)
        Na, sa = act["team_targets"], max(act["target_share"], 1e-3)
        ypt_a = act["rec_yds"] / max(act["targets"], 1)
        dec = dict(proj_team_targets=round(Np, 1), proj_share=round(sp_, 3), proj_yds_per_target=round(ypt_p, 2),
                   log_volume=round(float(np.log(Na / Np)), 3), log_allocation=round(float(np.log(sa / sp_)), 3),
                   log_conversion=round(float(np.log(max(ypt_a, 0.1) / max(ypt_p, 0.1))), 3) if act["targets"] else None)
    rdec = None
    if proj["rush_att"] and proj["rush_att"]["mean"] > 1 and act["team_designed_rushes"] > 0:
        ids = [p["gsis"] for p in fz["meta"]["players"].get(team, []) if p.get("role") != "QB"]
        team_c = sum(r["distribution"]["mean"] for r in fz.get("unconditional_records", [])
                     if r["method"] == "mc" and r.get("player_id") in ids and r["market"] == "rush_att")
        qbset = {p["gsis"] for p in fz["meta"]["players"].get(team, []) if p.get("role") == "QB"}
        act_nonqb = int((~rs.rusher_player_id.isin(qbset)).sum())
        ps, as_ = proj["rush_att"]["mean"] / max(team_c, 1), act["carries"] / max(act_nonqb, 1)
        rdec = dict(proj_team_nonqb_carries=round(team_c, 1), actual_team_nonqb_carries=act_nonqb,
                    proj_carry_share=round(ps, 3), actual_carry_share=round(as_, 3),
                    log_volume=round(float(np.log(max(act_nonqb, 1) / max(team_c, 1))), 3),
                    log_allocation=round(float(np.log(max(as_, 1e-3) / max(ps, 1e-3))), 3),
                    proj_carries_mean=proj["rush_att"]["mean"], actual_carries=act["carries"],
                    proj_ypc=round(proj["rush_yds"]["mean"] / max(proj["rush_att"]["mean"], .1), 2),
                    actual_ypc=round(act["rush_yds"] / max(act["carries"], 1), 2), team_designed_rushes=act["team_designed_rushes"])
    return dict(player_id=pid, player=names.get(pid, pid), team=team, opp=opp, game_id=gid, in_sim_v7_model=modeled,
                excluded_pregame=excluded, census_reason=census_reason, qb_listed=qb_listed, qb_actual=qb_actual_name,
                sim_v7_mc=proj, sim_v7_gr=projg, sp=sp, actual=act, receiving_decomposition=dec,
                rushing_check=rdec, team_ftn=team_ftn)


def classify(r):
    """Automated, evidence-tagged classification. Everything here is VERIFIED arithmetic on official pbp vs the
    frozen projection; causes beyond that are listed as hypotheses for the analyst, not facts."""
    v = []
    a, p = r["actual"], r["sim_v7_mc"]
    if not r["in_sim_v7_model"] and not r["excluded_pregame"]:
        v.append("OMITTED_FROM_BASE_MODEL (no projection)")
    if r["excluded_pregame"] and (a["targets"] + a["carries"]) > 0:
        v.append("EXCLUDED_BUT_PLAYED")
    d = r["receiving_decomposition"]
    if d:
        parts = {k: d[k] for k in ("log_volume", "log_allocation", "log_conversion") if d.get(k) is not None}
        if parts:
            big = max(parts, key=lambda k: abs(parts[k]))
            v.append(f"LARGEST_RECEIVING_FACTOR={big.replace('log_', '')} ({parts[big]:+.2f} log)")
    if p.get("rec_yds") and p["rec_yds"].get("p90") is not None:
        if a["rec_yds"] > p["rec_yds"]["p90"]:
            v.append("REC_YDS_ABOVE_P90")
        elif a["rec_yds"] < p["rec_yds"].get("p10", -1):
            v.append("REC_YDS_BELOW_P10")
    if p.get("rush_yds") and p["rush_yds"].get("p90") is not None and p["rush_att"] and p["rush_att"]["mean"] > 1:
        if a["rush_yds"] > p["rush_yds"]["p90"]:
            v.append("RUSH_YDS_ABOVE_P90")
        elif a["rush_yds"] < p["rush_yds"].get("p10", -1):
            v.append("RUSH_YDS_BELOW_P10")
    if a["rec_20plus"] or a["rush_10plus"] >= 2:
        v.append(f"EXPLOSIVE: {a['rec_20plus']} rec 20+, {a['rush_10plus']} rush 10+")
    if r["qb_listed"] and r["qb_actual"] and not r["qb_actual"][0].startswith(r["qb_listed"]):
        v.append(f"QB_CHANGE: listed {r['qb_listed']}, threw {r['qb_actual']}")
    return v


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--frozen", default="/mnt/project-files/slate-2026-11-29-inactives/sim_v7_slate")
    ap.add_argument("--late", default="/mnt/project-files/slate-2026-11-29-late/sim_v7_slate")
    ap.add_argument("--sp", required=True)
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    games = frozen_games(a.frozen, a.late)
    T = D.targets()
    T = T[T.game_date == W12]
    Tf = D.targets(with_ftn=True)
    Tf = Tf[Tf.game_date == W12]
    R = D.rushes()
    R = R[R.game_date == W12]
    S = D.dropbacks()
    S = S[S.game_date == W12]
    snaps = D.snaps()
    names = D.player_names()
    ros = D.roster_2026()
    team_of = dict(zip(ros[ros.week == 12].gsis_id, ros[ros.week == 12].team))
    played = set(T.game_id) | set(R.game_id)
    rows = []
    for pid in PLAYERS + ARI_RBS:
        tm = team_of.get(pid)
        gid = next((g for g in games if tm and (f"_{tm}_" in g + "_" or g.endswith("_" + tm))), None)
        if gid is None:
            rows.append(dict(player_id=pid, player=names.get(pid, pid), status="NO_SUNDAY_SLATE_GAME"))
            continue
        if gid not in played:
            rows.append(dict(player_id=pid, player=names.get(pid, pid), game_id=gid, status="GAME_NOT_FINAL_IN_PBP"))
            continue
        fz = json.load(open(games[gid]))
        spf = os.path.join(a.sp, f"{gid}.sp.json")
        sp_recs = json.load(open(spf))["records"] if os.path.exists(spf) else []
        cen = os.path.join(a.sp, f"{gid}.{tm}.census.csv")
        reason = None
        if os.path.exists(cen):
            c = pd.read_csv(cen)
            x = c[c.player_id == pid]
            reason = x.reason.iloc[0] if len(x) else "NOT_ON_WEEK12_ROSTER_FILE"
        r = player_row(pid, gid, fz, sp_recs, T, Tf, R, S, snaps, names, reason)
        r["findings"] = classify(r)
        rows.append(r)
    json.dump(rows, open(os.path.join(a.out, "w12_forensics.json"), "w"), indent=1, default=float)
    # slate-wide omission audit: players who recorded a target or carry but had no sim_v7 projection
    om = []
    for gid, path in games.items():
        if gid not in played:
            continue
        fz = json.load(open(path))
        mod = {p["gsis"] for tm in fz["meta"]["players"] for p in fz["meta"]["players"][tm]}
        exc = set(fz["meta"]["game"].get("exclude", []))
        tt = T[T.game_id == gid].groupby(["posteam", "receiver_player_id"]).agg(t=("cmp", "size"), y=("yds", "sum"))
        rr = R[R.game_id == gid].groupby(["posteam", "rusher_player_id"]).agg(c=("yds", "size"), ry=("yds", "sum"))
        tt.index.names = ["team", "pid"]
        rr.index.names = ["team", "pid"]
        both = tt.join(rr, how="outer").fillna(0)
        for (tm, pid), x in both.iterrows():
            if pid not in mod:
                om.append(dict(game_id=gid, team=tm, player=names.get(pid, pid), player_id=pid, targets=int(x.t),
                               rec_yds=float(x.y), carries=int(x.c), rush_yds=float(x.ry),
                               excluded_pregame=pid in exc,
                               week12_roster_status=ros.loc[(ros.gsis_id == pid) & (ros.week == 12), "status"].tolist()))
    pd.DataFrame(om).sort_values(["rec_yds"], ascending=False).to_csv(os.path.join(a.out, "w12_unprojected_producers.csv"), index=False)
    print(len(rows), "players;", len(om), "unprojected producers")


if __name__ == "__main__":
    main()
