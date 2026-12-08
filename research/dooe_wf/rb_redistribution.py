"""Eq H test: where does a vacated designed-carry (or target) share go when a player with a meaningful pregame
EWMA share is inactive? Compares the observed reallocation with the proportional rule DOOE uses (vacated share is
redistributed over active players in proportion to their pregame shares, plus an unmodelled 'new player' bucket).

Pregame shares: engines.dooe.models.share_history (EWMA alpha .3, data strictly before each game).
Active set: players with offensive snaps > 0 in the game (postgame fact, used here only to define the case).

    PYTHONPATH=. python research/dooe_wf/rb_redistribution.py --out runs/dooe_wf_bench/rb_redistribution.json
"""
import argparse, json
import numpy as np, pandas as pd

from engines.dooe import data as D, models as M
from engines.spatial import data as SD

BLOCKS = {"development_2025_w10_18": (2025, range(10, 19)), "evaluation_2026_w4_12": (2026, range(4, 13))}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    pre, _ = M.share_history("2026-11-29")
    sn = SD.snaps()
    on = sn[sn.offense_snaps > 0].groupby("game_id").gsis_id.apply(set).to_dict()
    pos = SD.positions()
    p = D.plays()
    gw = p.groupby("game_id")[["season", "week"]].first()
    kinds = {"rush": (p[p.is_des], "rusher_player_id", "RB"), "tgt": (p[p.is_tgt], "receiver_player_id", None)}
    out = {}
    for blk, (season, weeks) in BLOCKS.items():
        res = {}
        for k, (x, col, grp) in kinds.items():
            c = x.groupby(["game_id", "posteam", col]).size()
            tot = x.groupby(["game_id", "posteam"]).size()
            rows = []
            for (g, t), e in pre.items():
                if g not in gw.index or gw.loc[g, "season"] != season or gw.loc[g, "week"] not in weeks:
                    continue
                act = on.get(g)
                if not act or (g, t) not in tot.index:
                    continue
                er = e[k]
                s = sum(er.values())
                if s <= 0:
                    continue
                v = M.vacated(er, act)
                if v < 0.15:
                    continue
                sh = (c.loc[(g, t)] / tot.loc[(g, t)]).to_dict()
                act_prior = {q: val / s for q, val in er.items() if q in act}
                S = sum(act_prior.values())
                # proportional rule: each active player's expected share = prior / S (renormalised over actives)
                gain_obs = sum(sh.get(q, 0) - val for q, val in act_prior.items())
                new = sum(val for q, val in sh.items() if q not in act_prior)
                if grp:
                    S_g = sum(val for q, val in act_prior.items() if pos.get(q) == grp)
                    obs_g = sum(sh.get(q, 0) for q, val in act_prior.items() if pos.get(q) == grp)
                    prop_g = S_g / max(S, 1e-9)
                else:
                    S_g = obs_g = prop_g = np.nan
                lead = max(act_prior, key=act_prior.get) if act_prior else None
                rows.append(dict(game_id=g, team=t, vacated=v, gain_to_prior_actives=gain_obs / v, to_new=new / v,
                                 lead_obs=sh.get(lead, 0) if lead else np.nan,
                                 lead_prop=(act_prior[lead] / S) if lead else np.nan,
                                 grp_obs=obs_g, grp_prop=prop_g))
            d = pd.DataFrame(rows)
            if not len(d):
                continue
            res[k] = dict(n_team_games=int(len(d)), mean_vacated=float(d.vacated.mean()),
                          share_of_vacancy_to_prior_actives=float(d.gain_to_prior_actives.mean()),
                          share_of_vacancy_to_players_without_prior_share=float(d.to_new.mean()),
                          lead_active_obs_minus_proportional=float((d.lead_obs - d.lead_prop).mean()),
                          lead_active_mae_proportional=float((d.lead_obs - d.lead_prop).abs().mean()))
            if grp:
                res[k]["active_RB_group_obs_minus_proportional"] = float((d.grp_obs - d.grp_prop).mean())
        out[blk] = res
    json.dump(out, open(a.out, "w"), indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
