"""Independent reproduction and challenge of the Week 12 opportunity diagnostic (spec section 2).

Inputs
  runs/spatial_forensics_w12/w12_forensics.json   the committed forensic JSON ChatGPT read (proj_team_targets =
                                                  0.96 x frozen MC QB pass_att MEDIAN, per forensics.py)
  runs/dooe_w12/frozen_team_volume.json           exact team draws recovered by re-executing the frozen mc/gr runs
  nflverse pbp (9 games) + ESPN summary (LV_CLE)  official finals, DOOE counting definitions (engines/dooe/data.py)

    PYTHONPATH=. python research/dooe_w12/diagnostic.py --out runs/dooe_w12/diagnostic.json
"""
import argparse, json, os
import numpy as np, pandas as pd

from engines.dooe import data as D, espn as ES

W12 = ["2026_12_ATL_MIN", "2026_12_BAL_HOU", "2026_12_LV_CLE", "2026_12_NE_LAC", "2026_12_NO_CIN",
       "2026_12_NYG_IND", "2026_12_NYJ_MIA", "2026_12_SEA_SF", "2026_12_TEN_JAX", "2026_12_WAS_ARI"]
CHATGPT = {"CIN": (34.6, 18, 26, 27), "ARI": (31.7, 27, 29, 33), "WAS": (29.8, 30, 35, 22), "NE": (25.9, 20, 25, 29),
           "LAC": (24.0, 30, 38, 30), "SEA": (27.8, 24, 38, 23), "TEN": (28.8, 35, 44, 24), "MIA": (25.0, 40, 46, 20),
           "BAL": (27.8, 21, 27, 33), "HOU": (27.8, 38, 51, 24), "NYG": (30.7, 22, 27, 25), "SF": (25.0, 35, 37, 25)}


def actuals():
    nv = D.team_games(games=set(W12))
    nv["source"] = "nflverse_pbp_2026_w1_12_pulled_20261130T0230Z"
    have = set(nv.game_id)
    es = [ES.team_counts(ES.load(g), g) for g in W12 if g not in have]
    a = pd.concat([nv] + es, ignore_index=True)
    return a.set_index("posteam")


def err(p, y):
    p, y = np.asarray(p, float), np.asarray(y, float)
    return dict(n=int(len(p)), mae=float(np.abs(p - y).mean()), rmse=float(np.sqrt(((p - y) ** 2).mean())),
                mean_proj=float(p.mean()), mean_actual=float(y.mean()), bias=float((p - y).mean()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    A = actuals()
    fz = json.load(open("runs/dooe_w12/frozen_team_volume.json"))
    fx = json.load(open("runs/spatial_forensics_w12/w12_forensics.json"))
    rep = {}
    # ---- 1. reproduce ChatGPT's table from the committed forensic JSON
    proj_f = {}
    for r in fx:
        d = r.get("receiving_decomposition")
        if d and r["team"] not in proj_f:
            proj_f[r["team"]] = (d["proj_team_targets"], r["actual"]["team_targets"], r["actual"]["team_dropbacks"],
                                 r["actual"]["team_designed_rushes"])
    rep["forensic_json_matches_chatgpt_table"] = {t: proj_f.get(t) == v for t, v in CHATGPT.items()}
    teams12 = list(CHATGPT)
    p12 = [CHATGPT[t][0] for t in teams12]
    y12 = [CHATGPT[t][1] for t in teams12]
    db12 = [CHATGPT[t][2] for t in teams12]
    rep["chatgpt_reproduced"] = err(p12, y12)
    rep["chatgpt_reproduced"]["pooled_target_per_dropback"] = float(np.sum(y12) / np.sum(db12))
    conv = np.array(y12) / np.array(db12)
    rep["chatgpt_reproduced"]["team_conversion_range"] = [float(conv.min()), float(conv.max())]
    rep["chatgpt_reproduced"]["oracle_0.87_x_dropbacks"] = err(0.87 * np.array(db12), y12)
    # our own recount of the 12 actuals under the documented definitions
    rep["actual_recount_matches"] = {t: [int(A.loc[t, "targets"]), int(A.loc[t, "dropbacks"]), int(A.loc[t, "designed"])]
                                     == list(CHATGPT[t][1:]) for t in teams12}
    # ---- 2. challenge the denominators: the exact frozen team distributions (all 20 offenses)
    rows = []
    for g in W12:
        for t, d in fz[g]["teams"].items():
            mc, gr = d["mc"], d["gr"]
            rows.append(dict(game_id=g, team=t, proj_chatgpt=proj_f.get(t, (np.nan,))[0],
                             mc_team_targets_mean=mc["team_targets"]["mean_mixture"],
                             mc_team_targets_median=mc["team_targets"]["pooled_median"],
                             mc_qb_att_mean=mc["qb_att"]["mean_mixture"],
                             mc_096_median=0.96 * mc["qb_att"]["pooled_median"],
                             mc_modeled_receiver_targets=mc["modeled_tgt"]["mean_mixture"],
                             mc_team_designed=mc["team_designed"]["mean_mixture"],
                             mc_team_skill_designed=mc["team_skill_designed"]["mean_mixture"],
                             mc_modeled_skill_carries=mc["modeled_skill_car"]["mean_mixture"],
                             mc_team_dropbacks_proxy=mc["team_dropbacks"]["mean_mixture"],
                             mc_scrambles=mc["team_scrambles"]["mean_mixture"],
                             gr_qb_att_mean=gr["qb_att"]["mean_mixture"],
                             gr_modeled_receiver_targets=gr["modeled_tgt"]["mean_mixture"],
                             gr_modeled_skill_carries=gr["modeled_skill_car"]["mean_mixture"],
                             act_targets=int(A.loc[t, "targets"]), act_dropbacks=int(A.loc[t, "dropbacks"]),
                             act_pass_att=int(A.loc[t, "pass_att"]), act_designed=int(A.loc[t, "designed"]),
                             act_scrambles=int(A.loc[t, "scrambles"]), act_sacks=int(A.loc[t, "sacks"]),
                             act_source=A.loc[t, "source"]))
    df = pd.DataFrame(rows)
    # actual non-QB designed carries
    p = D.plays()
    nq = {}
    for g in W12:
        x = p[(p.game_id == g) & p.is_des]
        if len(x):
            qbs = set(p[(p.game_id == g) & p.is_db].passer_player_id.dropna())
            for t, xx in x.groupby("posteam"):
                nq[t] = int((~xx.rusher_player_id.isin(qbs)).sum())
        else:   # LV_CLE from ESPN plays: designed rushes by non-QBs (QB names from the passing box)
            j = ES.load(g)
            pl = ES.plays(j)
            qbn = {a["athlete"]["displayName"] for t_ in j["boxscore"]["players"] for s in t_["statistics"]
                   if s["name"] == "passing" for a in s["athletes"]}
            qb_abbr = {n.split()[0][0] + "." + n.split()[-1] for n in qbn}
            for t, xx in pl[pl.des].groupby("off"):
                nq[t] = int((~xx.text.map(lambda s: any(s.startswith(q) or (" " + q + " ") in s for q in qb_abbr))).sum())
    df["act_nonqb_designed"] = df.team.map(nq)
    rep["rows"] = df.to_dict("records")
    m12 = df.team.isin(teams12)
    rep["targets"] = {
        "chatgpt_proxy_12": err(df.loc[m12, "proj_chatgpt"], df.loc[m12, "act_targets"]),
        "exact_mc_mean_12": err(df.loc[m12, "mc_team_targets_mean"], df.loc[m12, "act_targets"]),
        "exact_mc_mean_20": err(df.mc_team_targets_mean, df.act_targets),
        "exact_mc_median_20": err(df.mc_team_targets_median, df.act_targets),
        "gr_qb_att_mean_vs_targets_20": err(df.gr_qb_att_mean, df.act_targets),
        "gr_qb_att_mean_vs_pass_att_20": err(df.gr_qb_att_mean, df.act_pass_att),
        "mc_modeled_receivers_only_20": err(df.mc_modeled_receiver_targets, df.act_targets),
    }
    rep["conversion_all_20"] = {
        "pooled_targets_per_dropback": float(df.act_targets.sum() / df.act_dropbacks.sum()),
        "team_range": [float((df.act_targets / df.act_dropbacks).min()), float((df.act_targets / df.act_dropbacks).max())],
        "pooled_targets_per_pass_att": float(df.act_targets.sum() / df.act_pass_att.sum()),
    }
    # pregame-knowable conversion constant (league, 2025-26 before cutoff) vs the in-sample-looking 0.87
    tg = D.team_games("2026-11-29", "2025-09-01")
    k_pre = float(tg.targets.sum() / tg.dropbacks.sum())
    k_ins = float(df.act_targets.sum() / df.act_dropbacks.sum())
    rep["oracle_dropbacks_x_constant"] = {
        "QUARANTINE": "ORACLE: uses actual dropbacks; not a predictive result",
        "k_0.87": err(0.87 * df.act_dropbacks, df.act_targets),
        "k_pregame_league": dict(k=k_pre, **err(k_pre * df.act_dropbacks, df.act_targets)),
        "k_in_sample": dict(k=k_ins, **err(k_ins * df.act_dropbacks, df.act_targets)),
        "k_0.87_12": err(0.87 * df.loc[m12, "act_dropbacks"], df.loc[m12, "act_targets"]),
        "mc_internal_targets_per_dropback_proxy": float(df.mc_team_targets_mean.sum() / df.mc_team_dropbacks_proxy.sum()),
    }
    rep["rushing_nonqb"] = {
        "forensic_style_modeled_players_vs_all_nonqb": err(df.mc_modeled_skill_carries, df.act_nonqb_designed),
        "exact_mc_team_skill_designed_vs_all_nonqb": err(df.mc_team_skill_designed, df.act_nonqb_designed),
        "exact_mc_team_designed_vs_all_designed": err(df.mc_team_designed, df.act_designed),
        "gr_modeled_skill_carries_vs_all_nonqb": err(df.gr_modeled_skill_carries, df.act_nonqb_designed),
        "note": "frozen engine sim_v7.3.0: absent backs' carries sat in the _other bucket, so the modeled-player sum "
                "understates the team volume the engine actually drew; GR resampled drives drop absent players' carries.",
    }
    fx8 = [r for r in fx if r.get("rushing_check")]
    rep["rushing_nonqb"]["forensic_json_8_rows"] = err([r["rushing_check"]["proj_carries_mean"] for r in fx8],
                                                       [r["rushing_check"]["actual_carries"] for r in fx8])
    rep["rushing_nonqb"]["forensic_json_8_rows"]["note"] = "player-level rows (lead backs), not team volume"
    os.makedirs(os.path.dirname(a.out), exist_ok=True)
    json.dump(rep, open(a.out, "w"), indent=1, default=float)
    print(json.dumps({k: v for k, v in rep.items() if k != "rows"}, indent=1, default=float))


if __name__ == "__main__":
    main()
