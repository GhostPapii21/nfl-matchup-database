"""Rico's field-zone method (2026-12-15 19:32Z request).

1. Purdy's last 7 starts: where on the field he throws (6 zones = pass_length short/deep x
   pass_location left/middle/right, as charted in nflverse play-by-play).
2. Who got those targets, zone by zone (target share, yards, YPT, EPA).
3. NGS weekly layer for the same receivers (intended air yards, separation, cushion).
4. Chargers defense weeks 1-14 by zone: raw and opponent-adjusted yards/EPA allowed, by WR/TE/RB.
5. Zone-match score per SF receiver vs LAC, and a walk-forward backtest of the same score:
   dev 2024-25, held-out 2026, priors only (defense zones from earlier weeks, receiver zone mix
   from earlier games).

Zone = where the ball was thrown (pass_location), NOT where the receiver lined up. nflverse
'short' is air yards < ~15, 'deep' >= ~15 (charter's call, overlaps 8-16).

    python research/receiver_seesaw_2026-12-15/zones.py
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from engines import receiver_redistribution as rr  # noqa: E402

OUT = Path(__file__).resolve().parent / "out" / "zones"
OUT.mkdir(parents=True, exist_ok=True)
ZONES = [f"{d}_{s}" for d in ("short", "deep") for s in ("left", "middle", "right")]
PURDY_WEEKS = [6, 7, 9, 10, 11, 13, 14]   # last 7 Purdy starts (wk8 bye, wk12 Mac Jones started)
SF_NAMES = {"M.Evans": "Mike Evans", "D.Samuel": "Deebo Samuel", "K.Allen": "Keenan Allen",
            "G.Kittle": "George Kittle", "C.McCaffrey": "Christian McCaffrey"}
SHRINK = 30.0
NGS = ROOT / "data/historical/nflverse/charting/ngs_receiving_pulled_20261210T0509Z.parquet"


def load(season: int) -> pd.DataFrame:
    t = rr.targets(season)
    t = t[t.season_type.eq("REG") & t.pass_length.notna() & t.pass_location.notna()].copy()
    t["zone"] = t.pass_length + "_" + t.pass_location
    t["epa"] = t.epa.fillna(0.0)
    return t


def zone_table(df: pd.DataFrame, by: list[str]) -> pd.DataFrame:
    g = df.groupby(by + ["zone"]).agg(tgts=("yds", "size"), yds=("yds", "sum"), epa=("epa", "sum"),
                                      rec=("complete_pass", "sum"), expl=("explosive", "sum"))
    g["ypt"] = g.yds / g.tgts
    g["epa_t"] = g.epa / g.tgts
    return g.reset_index()


def adjusted_defense(t: pd.DataFrame, upto_week: int | None = None) -> pd.DataFrame:
    """Per defense x zone: yards/target allowed minus what each offense gets in that zone in its
    OTHER games (same window), shrunk toward 0 with SHRINK pseudo-targets."""
    d = t if upto_week is None else t[t.week < upto_week]
    if d.empty:
        return pd.DataFrame(columns=["defteam", "zone", "tgts", "adj_ypt", "adj_epa"])
    off = d.groupby(["posteam", "zone"]).agg(o_y=("yds", "sum"), o_e=("epa", "sum"), o_n=("yds", "size"))
    vs = d.groupby(["posteam", "defteam", "zone"]).agg(v_y=("yds", "sum"), v_e=("epa", "sum"), v_n=("yds", "size"))
    lg = d.groupby("zone").agg(l_y=("yds", "mean"), l_e=("epa", "mean"))
    m = vs.join(off, on=["posteam", "zone"]).reset_index().join(lg, on="zone")
    rest = (m.o_n - m.v_n).clip(lower=0)
    # offense expectation from its other games, shrunk to league when few other targets
    m["exp_y"] = ((m.o_y - m.v_y) + 10 * m.l_y) / (rest + 10)
    m["exp_e"] = ((m.o_e - m.v_e) + 10 * m.l_e) / (rest + 10)
    m["res_y"] = m.v_y - m.v_n * m.exp_y
    m["res_e"] = m.v_e - m.v_n * m.exp_e
    a = m.groupby(["defteam", "zone"]).agg(tgts=("v_n", "sum"), ry=("res_y", "sum"), re=("res_e", "sum")).reset_index()
    a["adj_ypt"] = a.ry / (a.tgts + SHRINK)
    a["adj_epa"] = a.re / (a.tgts + SHRINK)
    return a[["defteam", "zone", "tgts", "adj_ypt", "adj_epa"]]


def receiver_mix(t: pd.DataFrame) -> pd.DataFrame:
    c = t.groupby(["receiver_player_id", "zone"]).size().unstack(fill_value=0).reindex(columns=ZONES, fill_value=0)
    return c.div(c.sum(axis=1), axis=0)


# ---------------------------------------------------------------- SF / LAC description
def describe(t26: pd.DataFrame) -> dict:
    sf = t26[(t26.posteam == "SF") & t26.week.isin(PURDY_WEEKS) & (t26.passer == "B.Purdy")]
    res: dict = {"purdy_games": PURDY_WEEKS, "purdy_targets": int(len(sf))}
    pz = zone_table(sf, [])
    pz["share"] = pz.tgts / pz.tgts.sum()
    lg = zone_table(t26, [])
    lg["lg_share"] = lg.tgts / lg.tgts.sum()
    pz = pz.merge(lg[["zone", "lg_share", "ypt"]].rename(columns={"ypt": "lg_ypt"}), on="zone")
    pz.to_csv(OUT / "purdy_last7_zones.csv", index=False)
    res["purdy_zones"] = pz.round(3).to_dict("records")

    rz = zone_table(sf, ["receiver"])
    rz["share_of_zone"] = rz.tgts / rz.groupby("zone").tgts.transform("sum")
    rz["share_of_player"] = rz.tgts / rz.groupby("receiver").tgts.transform("sum")
    rz.to_csv(OUT / "sf_receiver_zones_last7.csv", index=False)
    piv = rz.pivot_table(index="receiver", columns="zone", values="tgts", fill_value=0).reindex(columns=ZONES, fill_value=0)
    piv["total"] = piv.sum(axis=1)
    piv = piv.sort_values("total", ascending=False)
    piv.to_csv(OUT / "sf_receiver_zone_targets_last7.csv")
    games = sf.groupby("receiver").week.apply(lambda w: sorted(set(int(x) for x in w)))
    res["receiver_games"] = {k: v for k, v in games.items() if k in SF_NAMES}

    # per week detail for the 4 receivers
    wk = zone_table(sf[sf.receiver.isin(SF_NAMES)], ["week", "receiver"])
    wk.to_csv(OUT / "sf_receiver_zones_by_week.csv", index=False)

    lac = t26[(t26.defteam == "LAC") & (t26.week <= 14)]
    lz = zone_table(lac, [])
    lz = lz.merge(lg[["zone", "ypt", "epa_t"]].rename(columns={"ypt": "lg_ypt", "epa_t": "lg_epa_t"}), on="zone")
    adj = adjusted_defense(t26[t26.week <= 14])
    lz = lz.merge(adj[adj.defteam == "LAC"][["zone", "adj_ypt", "adj_epa"]], on="zone")
    ranks = adj.assign(rk=adj.groupby("zone").adj_ypt.rank(ascending=False)).query("defteam=='LAC'")[["zone", "rk"]]
    lz = lz.merge(ranks.rename(columns={"rk": "adj_rank_of_32_worst_first"}), on="zone")
    lac_weeks = sorted(lac.week.unique())[-5:]
    last5 = zone_table(lac[lac.week.isin(lac_weeks)], [])[["zone", "tgts", "ypt", "epa_t"]]
    lz = lz.merge(last5.add_prefix("l5_").rename(columns={"l5_zone": "zone"}), on="zone")
    lz.to_csv(OUT / "lac_defense_zones_wk1_14.csv", index=False)
    res["lac_zones"] = lz.round(3).to_dict("records")
    res["lac_last5_weeks"] = [int(w) for w in lac_weeks]

    lp = zone_table(lac[lac.pos.isin(["WR", "TE", "RB"])], ["pos"])
    lgp = zone_table(t26[t26.pos.isin(["WR", "TE", "RB"])], ["pos"])[["pos", "zone", "ypt", "epa_t"]]
    lp = lp.merge(lgp.rename(columns={"ypt": "lg_ypt", "epa_t": "lg_epa_t"}), on=["pos", "zone"])
    lp.to_csv(OUT / "lac_defense_zones_by_pos.csv", index=False)
    res["lac_zones_by_pos"] = lp.round(3).to_dict("records")

    # SF receivers' season zone mix (all 2026 games, any QB) and match score vs LAC
    sfall = t26[(t26.posteam == "SF") & t26.receiver.isin(SF_NAMES)]
    mix = receiver_mix(sfall)
    mix.index = mix.index.map(sfall.drop_duplicates("receiver_player_id").set_index("receiver_player_id").receiver)
    lac_adj = adj[adj.defteam == "LAC"].set_index("zone").reindex(ZONES)
    match = {}
    for r, row in mix.iterrows():
        match[r] = {"zone_mix": row.round(3).to_dict(),
                    "match_ypt": float((row * lac_adj.adj_ypt.fillna(0)).sum()),
                    "match_epa": float((row * lac_adj.adj_epa.fillna(0)).sum())}
    res["match_vs_lac"] = match

    # NGS weekly overlay
    n = pd.read_parquet(NGS)
    n = n[(n.season == 2026) & (n.team_abbr == "SF") & (n.week > 0)]
    n = n[n.player_display_name.str.contains("Evans|Samuel|Allen|Kittle|McCaffrey")]
    cols = ["week", "player_display_name", "targets", "avg_intended_air_yards", "percent_share_of_intended_air_yards",
            "avg_separation", "avg_cushion", "avg_yac_above_expectation"]
    n[cols].sort_values(["player_display_name", "week"]).to_csv(OUT / "sf_ngs_weekly.csv", index=False)
    res["ngs_weeks_available"] = sorted(int(w) for w in n.week.unique())
    nl = n[n.week.isin(PURDY_WEEKS)].groupby("player_display_name").apply(
        lambda g: pd.Series({"weeks": len(g), "tgts": g.targets.sum(),
                             "aDOT": np.average(g.avg_intended_air_yards, weights=g.targets),
                             "sep": np.average(g.avg_separation, weights=g.targets),
                             "cushion": np.average(g.avg_cushion, weights=g.targets)}))
    res["ngs_last7_weighted"] = nl.round(2).to_dict("index")
    return res


# ---------------------------------------------------------------- walk-forward backtest
def panel(t: pd.DataFrame, season: int) -> pd.DataFrame:
    """One row per (game, receiver) for WR/TE with >= 15 prior targets in >= 3 prior games."""
    rows = []
    full = t
    t = t[t.pos.isin(["WR", "TE"])]
    gy = t.groupby(["game_id", "week", "posteam", "defteam", "receiver_player_id"]).agg(
        tg=("yds", "size"), y=("yds", "sum"), e=("epa", "sum")).reset_index()
    for wk in sorted(t.week.unique()):
        if wk < 4:
            continue
        prior = t[t.week < wk]
        adj = adjusted_defense(full, wk)
        adj = adj.pivot(index="defteam", columns="zone", values="adj_ypt").reindex(columns=ZONES).fillna(0)
        mix = receiver_mix(prior)
        pg = prior.groupby("receiver_player_id").agg(n=("yds", "size"), g=("game_id", "nunique"), y=("yds", "sum"))
        cur = gy[gy.week == wk]
        for r in cur.itertuples():
            if r.receiver_player_id not in pg.index or r.defteam not in adj.index:
                continue
            p = pg.loc[r.receiver_player_id]
            if p.n < 15 or p.g < 3:
                continue
            m = mix.loc[r.receiver_player_id]
            rows.append({"season": season, "week": wk, "game_id": r.game_id, "team": r.posteam,
                         "def": r.defteam, "rid": r.receiver_player_id,
                         "base_y": p.y / p.g, "base_tg": p.n / p.g, "y": r.y, "tg": r.tg,
                         "deep_share": m[[z for z in ZONES if z.startswith("deep")]].sum(),
                         "match": float((m * adj.loc[r.defteam]).sum()),
                         "def_deep": float(adj.loc[r.defteam, [z for z in ZONES if z.startswith("deep")]].mean())})
    return pd.DataFrame(rows)


def cluster_ci(df, fn, n=1000, seed=7):
    rng = np.random.default_rng(seed)
    gids = df.game_id.unique()
    idx = {g: np.where(df.game_id.values == g)[0] for g in gids}
    vals = []
    for _ in range(n):
        pick = rng.choice(gids, len(gids))
        vals.append(fn(df.iloc[np.concatenate([idx[g] for g in pick])]))
    return [float(np.nanpercentile(vals, 2.5)), float(np.nanpercentile(vals, 97.5))]


def evaluate(p: pd.DataFrame) -> dict:
    p = p.copy()
    p["resid"] = p.y - p.base_y
    p["pred_extra"] = p.base_tg * p.match
    out = {"n": int(len(p)), "games": int(p.game_id.nunique())}
    corr = lambda d: float(np.corrcoef(d.pred_extra, d.resid)[0, 1])
    out["corr_match_vs_yards_over_baseline"] = corr(p)
    out["corr_ci"] = cluster_ci(p, corr)
    # does adding match to the baseline lower MAE?
    b = float(np.abs(p.resid).mean())
    k = float(np.polyfit(p.pred_extra, p.resid, 1)[0]) if len(p) > 10 else 0.0
    out["fitted_slope"] = k
    # pick test: within team-game, among top-3 by baseline targets, does the best match out-gain the others?
    p["rk"] = p.groupby(["game_id", "team"]).base_tg.rank(ascending=False, method="first")
    top = p[p.rk <= 3]
    gains = []
    for _, g in top.groupby(["game_id", "team"]):
        if len(g) < 2:
            continue
        best = g.loc[g.match.idxmax()]
        gains.append(best.resid - g.drop(best.name).resid.mean())
    gains = np.array(gains)
    out["pick_best_match_minus_others_yds"] = float(gains.mean())
    out["pick_best_match_win_rate"] = float((gains > 0).mean())
    out["pick_n"] = int(len(gains))
    # vertical-threat test: deep-heavy receivers (>= 30% deep) vs the most deep-vulnerable third
    deep = p[p.deep_share >= 0.30]
    q = p.def_deep.quantile(2 / 3)
    vuln, rest = deep[deep.def_deep >= q], deep[deep.def_deep < q]
    out["vertical_vs_deep_weak_D"] = {"n_weak": int(len(vuln)), "n_rest": int(len(rest)),
                                      "resid_weak": float(vuln.resid.mean()), "resid_rest": float(rest.resid.mean()),
                                      "diff": float(vuln.resid.mean() - rest.resid.mean()),
                                      "diff_ci": cluster_ci(deep, lambda d: d[d.def_deep >= q].resid.mean() - d[d.def_deep < q].resid.mean())}
    out["baseline_mae"] = b
    return out


def sf_check(p26: pd.DataFrame) -> pd.DataFrame:
    names = rr.targets(2026)[["receiver_player_id", "receiver"]].drop_duplicates("receiver_player_id").set_index("receiver_player_id").receiver
    s = p26[(p26.team == "SF")].copy()
    s["name"] = s.rid.map(names)
    s = s[s.name.isin(SF_NAMES)]
    s["resid"] = s.y - s.base_y
    s = s.sort_values(["week", "match"], ascending=[True, False])
    s["match_rank_in_game"] = s.groupby("week").match.rank(ascending=False).astype(int)
    s["yds_rank_in_game"] = s.groupby("week").y.rank(ascending=False, method="min").astype(int)
    return s[["week", "def", "name", "match", "match_rank_in_game", "base_y", "y", "resid", "yds_rank_in_game", "deep_share", "def_deep"]]


def main():
    t26 = load(2026)
    res = describe(t26)
    panels = {}
    for s in (2024, 2025, 2026):
        t = t26 if s == 2026 else load(s)
        panels[s] = panel(t, s)
    dev = pd.concat([panels[2024], panels[2025]])
    res["backtest_dev_2024_25"] = evaluate(dev)
    res["backtest_heldout_2026"] = evaluate(panels[2026])
    sf = sf_check(panels[2026])
    sf.to_csv(OUT / "sf_match_vs_outcome_2026.csv", index=False)
    res["sf_games"] = sf.round(2).to_dict("records")
    pd.concat(panels.values()).to_csv(OUT / "zone_match_panel.csv", index=False)
    (OUT / "zones.json").write_text(json.dumps(res, indent=2, default=float))
    print(json.dumps({k: res[k] for k in ("backtest_dev_2024_25", "backtest_heldout_2026")}, indent=2, default=float))


if __name__ == "__main__":
    main()
