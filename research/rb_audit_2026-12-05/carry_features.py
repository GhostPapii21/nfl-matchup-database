"""Point-in-time carry features for every RB carry from 2024 wk6 to 2026 wk12.
For target week T only carries with t < T enter: player W13 appearances, defense last-13 games, offense last-13 games,
league lane means from the prior 34 weeks-of-play. Stores sums and counts so shrinkage k can be tuned later."""
import numpy as np, pandas as pd
from common import load, window_games, def_window, LANES, OUT

c, g, t = load()
c["e10"] = (c.yards >= 10).astype(float); c["e20"] = (c.yards >= 20).astype(float); c["st"] = (c.yards <= 0).astype(float)
c["yw"] = c.yards.clip(-10, 30)
K_RUSHER = 300.0   # fixed for residualising defenses (from variance_components: k ~ 170-560)
Ts = sorted(c.t.unique()); Ts = [T for T in Ts if T >= 202406]
rows = []
for T in Ts:
    tgt = c[c.t == T]
    prior = c[(c.t < T) & (c.t >= T - 200)]  # current + previous season
    mu = prior.groupby("lane").yw.mean(); mu_e10 = prior.e10.mean(); mu_e20 = prior.e20.mean(); mu_st = prior.st.mean()
    prior = prior.assign(r=prior.yw - prior.lane.map(mu))
    # rusher overall effect from all prior carries (used to residualise defenses / offenses)
    rr = prior.groupby("rusher_player_id").r.agg(["sum", "size"]); r_rush = rr["sum"] / (rr["size"] + K_RUSHER)
    prior["r2"] = prior.r - prior.rusher_player_id.map(r_rush).fillna(0)
    # player W13 window carries
    wg = window_games(g, T)[["player_id", "game_id"]].rename(columns={"player_id": "rusher_player_id"})
    pw = prior.merge(wg, on=["rusher_player_id", "game_id"])
    P = pw.groupby("rusher_player_id").agg(p_n=("r", "size"), p_s=("r", "sum"), p_e10=("e10", "sum"), p_e20=("e20", "sum"), p_st=("st", "sum"))
    PL = pw.groupby(["rusher_player_id", "lane"]).agg(pl_n=("r", "size"), pl_s=("r", "sum"), pl_e10=("e10", "sum"))
    # season-long (all prior 2 seasons) player effect as alternative long-term ability
    PA = prior.groupby("rusher_player_id").agg(pa_n=("r", "size"), pa_s=("r", "sum"))
    # defense last 13 games
    dw = def_window(t, T); dd = prior.merge(dw, on=["defteam", "game_id"])
    D = dd.groupby("defteam").agg(d_n=("r2", "size"), d_s=("r2", "sum"), d_e10=("e10", "sum"), d_e20=("e20", "sum"), d_st=("st", "sum"))
    DL = dd.groupby(["defteam", "lane"]).agg(dl_n=("r2", "size"), dl_s=("r2", "sum"), dl_e10=("e10", "sum"))
    # offense last 13 games lane shares (team run-direction tendency)
    ow = t[t.t < T].sort_values("t").groupby("posteam", group_keys=False).tail(13)[["posteam", "game_id"]]
    oo = prior.merge(ow, on=["posteam", "game_id"])
    OL = oo.groupby(["posteam", "lane"]).size().rename("ol_n").reset_index()
    O = oo.groupby("posteam").agg(o_n=("r2", "size"), o_s=("r2", "sum"))
    DLsh = dd.groupby(["defteam", "lane"]).size().rename("dsh_n").reset_index()
    lg_share = prior.lane.value_counts(normalize=True)
    x = tgt.copy()
    x["mu_l"] = x.lane.map(mu); x["mu_e10"] = mu_e10; x["mu_e20"] = mu_e20; x["mu_st"] = mu_st
    x = x.join(P, on="rusher_player_id").join(PL, on=["rusher_player_id", "lane"]).join(PA, on="rusher_player_id")
    x = x.join(D, on="defteam").join(DL, on=["defteam", "lane"]).join(O, on="posteam")
    # lane-choice inputs: for every target carry keep the 7-vector of player counts, offense counts, defense residual by lane
    pl7 = pw.groupby(["rusher_player_id", "lane"]).size().unstack(fill_value=0).reindex(columns=LANES, fill_value=0)
    ol7 = OL.pivot(index="posteam", columns="lane", values="ol_n").reindex(columns=LANES).fillna(0)
    dl7s = DL["dl_s"].unstack().reindex(columns=LANES).fillna(0); dl7n = DL["dl_n"].unstack().reindex(columns=LANES).fillna(0)
    dsh7 = DLsh.pivot(index="defteam", columns="lane", values="dsh_n").reindex(columns=LANES).fillna(0)
    for L in LANES:
        x[f"pc_{L}"] = x.rusher_player_id.map(pl7[L]) if L in pl7 else 0
        x[f"oc_{L}"] = x.posteam.map(ol7[L])
        x[f"ds_{L}"] = x.defteam.map(dl7s[L]); x[f"dn_{L}"] = x.defteam.map(dl7n[L]); x[f"dsh_{L}"] = x.defteam.map(dsh7[L])
        x[f"lg_{L}"] = lg_share.get(L, 1 / 7)
    rows.append(x)
F = pd.concat(rows, ignore_index=True)
num = [c_ for c_ in F.columns if c_.startswith(("p_", "pl_", "pa_", "d_", "dl_", "o_", "pc_", "oc_", "ds_", "dn_", "dsh_"))]
F[num] = F[num].fillna(0)
F.to_parquet(OUT / "carry_features.parquet")
print(F.shape, F.groupby("season").size().to_dict())
