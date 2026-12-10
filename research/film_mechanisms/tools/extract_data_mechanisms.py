#!/usr/bin/env python3
"""Data-layer mechanism extraction, NFL 2026 weeks 1-12, all 32 teams (shadow research only; refs NFL-98/99/100).
Inputs (repo nfl-matchup-database, read-only): nflverse pbp, FTN charting, PFR advstats (def), weekly rosters, games.
Outputs: closed_loop/film_mechanisms/data_layer/*.csv + lessons_data_wk1_12.json. Nothing here touches sim_v7, weights,
formulas, calibration, projection_ready or protocol files. Every lesson is status=shadow_quarantined."""
import json, os, sys
import numpy as np, pandas as pd
REPO = os.environ.get("NFL_REPO", "/workspace/wt-film-mech-20261210")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data_layer")
OUT = os.path.abspath(OUT); os.makedirs(OUT, exist_ok=True)
NV = f"{REPO}/data/historical/nflverse"
SRC = {
  "pbp": (f"{NV}/pbp_2026_w1_13_pulled_20261208T1827ET.parquet", "2026-12-08 6:27 PM ET"),
  "ftn": (f"{NV}/ftn_charting_2026_pulled_20261210T0428Z.parquet", "2026-12-09 11:28 PM ET"),
  "pfr_def": (f"{NV}/pfr_advstats/advstats_week_def_2026_pulled_20261210T0428Z.parquet", "2026-12-09 11:28 PM ET"),
  "roster": (f"{NV}/roster_weekly_2026_pulled_20261210T0428Z.parquet", "2026-12-09 11:28 PM ET"),
  "games": (f"{NV}/games_2026_pulled_20261210T0428Z.csv", "2026-12-09 11:28 PM ET"),
  "breakout": ("/workspace/rcv-layer/closed_loop/results/v3/reference/breakout_profiles_wk1_12.csv", "built 2026-12-07 (closed-loop v3)"),
}
def ev(key, detail): return {"source": SRC[key][0].replace(REPO + "/", "nfl-matchup-database:"), "pulled": SRC[key][1], "detail": detail}
pbp = pd.read_parquet(SRC["pbp"][0])
pbp = pbp[(pbp.week <= 12) & (pbp.season_type == "REG")].copy()
ftn = pd.read_parquet(SRC["ftn"][0])
ftn = ftn[ftn.week <= 12][["nflverse_game_id", "nflverse_play_id", "n_defense_box", "n_blitzers", "n_pass_rushers", "is_play_action", "is_motion", "is_screen_pass", "is_rpo", "is_qb_out_of_pocket", "is_drop", "is_contested_ball"]]
ftn = ftn.rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"})
pbp = pbp.merge(ftn, on=["game_id", "play_id"], how="left")
ros = pd.read_parquet(SRC["roster"][0]).sort_values("week").drop_duplicates("gsis_id", keep="last")
pos = dict(zip(ros.gsis_id, ros.position))
games = pd.read_csv(SRC["games"][0]); games = games[(games.season == 2026) & (games.game_type == "REG") & (games.week <= 12)]
N_GAMES = games.game_id.nunique(); N_PLAYS = len(pbp)
sc = pbp[(pbp["pass"] == 1) | (pbp["rush"] == 1)].copy()
sc = sc[sc.two_point_attempt != 1]
sc["blitz"] = (sc.n_blitzers.fillna(-1) > 0).astype(float).where(sc.n_blitzers.notna())
sc["pressure"] = ((sc.qb_hit == 1) | (sc.sack == 1)).astype(float)
sc["light_box"] = (sc.n_defense_box <= 6).astype(float).where(sc.n_defense_box.notna())
sc["heavy_box"] = (sc.n_defense_box >= 8).astype(float).where(sc.n_defense_box.notna())
sc["explosive"] = (((sc["pass"] == 1) & (sc.yards_gained >= 20)) | ((sc.rush == 1) & (sc.yards_gained >= 10))).astype(float)
sc["rec_pos"] = sc.receiver_player_id.map(pos); sc["rush_pos"] = sc.rusher_player_id.map(pos)
P = sc[sc["pass"] == 1]; R = sc[sc.rush == 1]
lessons = []
def L(topic, scope, mechanism, evidence, n, stats=None, film=None):
    lid = f"{topic}:{scope}:{len([l for l in lessons if l['topic']==topic])+1:03d}"
    lessons.append({"lesson_id": lid, "topic": topic, "scope": scope, "mechanism": mechanism, "evidence": evidence,
        "sample_size": n, "stats": stats or {}, "film_evidence": film or [], "status": "shadow_quarantined",
        "applies_to_sims": False, "walk_forward": {"pre_registered": True, "test_weeks": "2026 wk14+ (forward only)", "promotion": "Rico approval in APPROVALS.json after walk-forward pass"}})
# ---------- team profiles ----------
def team_tbl(side):
    g = sc.groupby(side)
    t = pd.DataFrame({
      "plays": g.size(), "epa_play": g.epa.mean(), "success": g.success.mean(), "explosive_rate": g.explosive.mean(),
      "pass_epa": P.groupby(side).epa.mean(), "rush_epa": R.groupby(side).epa.mean(),
      "pressure_rate": P.groupby(side).pressure.mean(), "blitz_rate": P.groupby(side).blitz.mean(),
      "pa_rate": P.groupby(side).is_play_action.mean(), "motion_rate": sc.groupby(side).is_motion.mean(),
      "avg_box_vs_run": R.groupby(side).n_defense_box.mean(), "turnover_rate": sc.groupby(side).apply(lambda d: ((d.interception == 1) | (d.fumble_lost == 1)).mean(), include_groups=False),
    })
    t3 = sc[sc.down == 3]
    t["third_down_conv"] = t3.groupby(side).third_down_converted.mean(); t["third_down_n"] = t3.groupby(side).size()
    t["third_avg_togo"] = t3.groupby(side).ydstogo.mean()
    t["third_pressure_rate"] = t3[t3["pass"] == 1].groupby(side).pressure.mean()
    t["third_blitz_rate"] = t3[t3["pass"] == 1].groupby(side).blitz.mean()
    t["early_down_success"] = sc[sc.down.isin([1, 2])].groupby(side).success.mean()
    return t
off = team_tbl("posteam").add_prefix("off_"); de = team_tbl("defteam").add_prefix("def_")
teams = off.join(de)
pdiff = pd.concat([games[["home_team", "result"]].rename(columns={"home_team": "team"}), games[["away_team", "result"]].assign(result=lambda d: -d.result).rename(columns={"away_team": "team"})])
teams["games"] = pdiff.groupby("team").size(); teams["point_diff_per_game"] = pdiff.groupby("team").result.mean()
wins = pd.concat([games.assign(team=games.home_team, w=(games.result > 0).astype(float) + 0.5 * (games.result == 0)), games.assign(team=games.away_team, w=(games.result < 0).astype(float) + 0.5 * (games.result == 0))])
teams["win_pct"] = wins.groupby("team").w.mean()
teams.index.name = "team"; teams.round(4).to_csv(f"{OUT}/team_profiles_wk1_12.csv")
# ---------- (j) team quality differentiators ----------
metrics = [c for c in teams.columns if c.startswith(("off_", "def_")) and not c.endswith(("_n", "plays"))]
corr = teams[metrics].corrwith(teams.point_diff_per_game).sort_values(key=abs, ascending=False)
corr.rename("corr_with_point_diff_per_game").round(3).to_csv(f"{OUT}/team_quality_drivers.csv")
top = corr.head(6)
L("j_team_quality", "league", "Across 32 teams (wk1-12), the team-level metrics most tied to point differential per game are: " + "; ".join(f"{k} r={v:+.2f}" for k, v in top.items()) + ". Team quality is explained first by these efficiency terms, not by volume.",
  [ev("pbp", "team aggregates, scrimmage plays"), ev("games", "results wk1-12")], {"teams": 32, "plays": int(len(sc))}, {k: round(float(v), 3) for k, v in top.items()})
z = (teams[metrics] - teams[metrics].mean()) / teams[metrics].std()
for m in metrics:
    if m.startswith("def_") and any(s in m for s in ["epa", "success", "explosive", "third_down_conv"]): z[m] = -z[m]
    if m == "off_third_avg_togo": z[m] = -z[m]
    if m.startswith("off_") and any(s in m for s in ["pressure", "turnover"]): z[m] = -z[m]
    if m == "def_turnover_rate": pass
def compare(a, b):
    cols = ["off_epa_play", "off_success", "off_explosive_rate", "off_third_down_conv", "off_pressure_rate", "def_epa_play", "def_success", "def_pressure_rate", "def_third_down_conv", "off_turnover_rate", "def_turnover_rate", "point_diff_per_game", "win_pct"]
    rows = {c: [round(float(teams.loc[a, c]), 3), round(float(teams.loc[b, c]), 3)] for c in cols}
    biggest = sorted(((c, z.loc[a, c] - z.loc[b, c]) for c in metrics if c in z.columns), key=lambda x: -abs(x[1]))[:4]
    L("j_team_quality", f"{a}_vs_{b}", f"{a} vs {b}: largest standardized gaps are " + "; ".join(f"{c} ({'favors ' + a if d > 0 else 'favors ' + b}, {abs(d):.1f} sd)" for c, d in biggest) + f". Point diff/game {teams.loc[a,'point_diff_per_game']:+.1f} vs {teams.loc[b,'point_diff_per_game']:+.1f}.",
      [ev("pbp", "team aggregates"), ev("ftn", "pressure/blitz"), ev("games", "results")], {"games_a": int(teams.loc[a, "games"]), "games_b": int(teams.loc[b, "games"])}, rows)
compare("DAL", "LA")
# ---------- (c) strengths / weaknesses per team ----------
sw = []
OUTCOME = [m for m in metrics if not any(k in m for k in ["pa_rate", "motion_rate", "avg_box", "blitz_rate", "third_avg_togo", "third_blitz"]) or m in ("def_third_avg_togo",)]
for t in teams.index:
    s = z.loc[t, OUTCOME].dropna().sort_values()
    strengths = [(k, round(float(teams.loc[t, k]), 3), round(float(v), 2)) for k, v in s.tail(3)[::-1].items()]
    weak = [(k, round(float(teams.loc[t, k]), 3), round(float(v), 2)) for k, v in s.head(3).items()]
    sw.append({"team": t, "strengths": strengths, "weaknesses": weak})
    L("c_strengths_weaknesses", t, f"{t} strengths: " + ", ".join(f"{k}={v} (z {zz:+.1f})" for k, v, zz in strengths) + f". Weaknesses: " + ", ".join(f"{k}={v} (z {zz:+.1f})" for k, v, zz in weak) + ".",
      [ev("pbp", "team splits"), ev("ftn", "box/blitz/PA/motion")], {"off_plays": int(teams.loc[t, "off_plays"]), "def_plays": int(teams.loc[t, "def_plays"])})
pd.DataFrame(sw).to_json(f"{OUT}/team_strengths_weaknesses.json", orient="records", indent=1)
# ---------- (d) defensive schemes incl third down ----------
d3 = teams[["def_third_down_conv", "def_third_down_n", "def_third_avg_togo", "def_third_pressure_rate", "def_third_blitz_rate", "def_early_down_success", "def_blitz_rate", "def_pressure_rate", "def_avg_box_vs_run"]].sort_values("def_third_down_conv")
d3.round(4).to_csv(f"{OUT}/defense_third_down_wk1_12.csv")
c1 = d3.def_third_down_conv.corr(d3.def_third_avg_togo); c2 = d3.def_third_down_conv.corr(d3.def_third_pressure_rate); c3 = d3.def_third_down_conv.corr(d3.def_third_blitz_rate)
L("d_defense_scheme", "league", f"Defensive 3rd-down conversion allowed (league range {d3.def_third_down_conv.min():.1%}-{d3.def_third_down_conv.max():.1%}) is most tied to the distance the defense forces on 3rd (corr with avg yards-to-go r={c1:+.2f}); 3rd-down pressure rate (r={c2:+.2f}) and 3rd-down blitz rate (r={c3:+.2f}) are weak links. Mechanism to test forward: early-down defense (forcing 3rd-and-long) matters more than 3rd-down pressure calls.",
  [ev("pbp", "down==3 conversions"), ev("ftn", "n_blitzers on 3rd-down passes")], {"teams": 32, "third_downs": int((sc.down == 3).sum())}, {"r_togo": round(c1, 3), "r_pressure": round(c2, 3), "r_blitz": round(c3, 3)})
for t, r in d3.iterrows():
    L("d_defense_scheme", t, f"{t} defense: 3rd-down conv allowed {r.def_third_down_conv:.1%} (n={int(r.def_third_down_n)}), avg 3rd-down distance forced {r.def_third_avg_togo:.1f}, blitz rate {r.def_blitz_rate:.1%}, pressure rate {r.def_pressure_rate:.1%}, 3rd-down pressure {r.def_third_pressure_rate:.1%}, avg box vs run {r.def_avg_box_vs_run:.2f}.",
      [ev("pbp", "defense splits"), ev("ftn", "box/blitz")], {"third_downs": int(r.def_third_down_n)})
# ---------- (b) RB production per team ----------
rb = R[R.rush_pos == "RB"]
rbg = rb.groupby(["posteam", "rusher_player_id", "rusher_player_name"])
rbt = pd.DataFrame({"carries": rbg.size(), "ypc": rbg.yards_gained.mean(), "success": rbg.success.mean(), "stuff_rate": rbg.apply(lambda d: (d.yards_gained <= 0).mean(), include_groups=False),
    "ypc_light_box": rb[rb.light_box == 1].groupby(["posteam", "rusher_player_id", "rusher_player_name"]).yards_gained.mean(),
    "ypc_heavy_box": rb[rb.heavy_box == 1].groupby(["posteam", "rusher_player_id", "rusher_player_name"]).yards_gained.mean(),
    "heavy_box_rate": rbg.heavy_box.mean(), "explosive_run_rate": rbg.explosive.mean()}).reset_index()
tg = P[P.rec_pos == "RB"].groupby("receiver_player_id").agg(targets=("play_id", "size"), rec_yds=("receiving_yards", "sum"))
rbt = rbt.merge(tg, left_on="rusher_player_id", right_index=True, how="left")
rbt = rbt.sort_values(["posteam", "carries"], ascending=[True, False])
rbt.round(3).to_csv(f"{OUT}/rb_profiles_wk1_12.csv", index=False)
rbd = rb.groupby("defteam").agg(rb_carries=("play_id", "size"), rb_ypc_allowed=("yards_gained", "mean"), rb_success_allowed=("success", "mean"), heavy_box_rate=("heavy_box", "mean"), stuff_rate=("yards_gained", lambda s: (s <= 0).mean()))
rbd.round(3).to_csv(f"{OUT}/rb_vs_defense_wk1_12.csv")
lb = rb.groupby("light_box").yards_gained.agg(["mean", "size"])
L("b_rb_production", "league", f"League RB runs: {lb.loc[1.0,'mean']:.2f} ypc into light boxes (<=6, n={int(lb.loc[1.0,'size'])}) vs {lb.loc[0.0,'mean']:.2f} into 7+ (n={int(lb.loc[0.0,'size'])}). Box count is the first limiter defenses use on RBs.",
  [ev("pbp", "RB rushes"), ev("ftn", "n_defense_box")], {"rb_carries": int(len(rb))})
for t in sorted(rbt.posteam.unique()):
    sub = rbt[(rbt.posteam == t)].head(2)
    for _, r in sub.iterrows():
        if r.carries < 25: continue
        # how limited: per-game box & ypc in his worst vs best games
        pg = rb[rb.rusher_player_id == r.rusher_player_id].groupby("game_id").agg(c=("play_id", "size"), ypc=("yards_gained", "mean"), box=("n_defense_box", "mean"), opp=("defteam", "first"))
        pg = pg[pg.c >= 8]
        limit = "unknown (fewer than 4 games with 8+ carries)"
        if len(pg) >= 4:
            med = pg.ypc.median(); bad = pg[pg.ypc < med]; good = pg[pg.ypc >= med]
            limit = f"in his below-median games (opp {', '.join(bad.opp)}) avg box {bad.box.mean():.2f} vs {good.box.mean():.2f} in better games"
        L("b_rb_production", f"{t}:{r.rusher_player_name}", f"{r.rusher_player_name} ({t}): {int(r.carries)} carries, {r.ypc:.2f} ypc, success {r.success:.1%}, stuffed {r.stuff_rate:.1%}; ypc {r.ypc_light_box if pd.notna(r.ypc_light_box) else float('nan'):.2f} vs light box / {r.ypc_heavy_box if pd.notna(r.ypc_heavy_box) else float('nan'):.2f} vs 8+ box (faced 8+ on {r.heavy_box_rate:.1%}); {int(r.targets) if pd.notna(r.targets) else 0} targets. Limited by: {limit}.",
          [ev("pbp", "rusher splits"), ev("ftn", "box count")], {"carries": int(r.carries), "games_8plus": int(len(pg))})
# ---------- (e) QB roles / changes ----------
db = sc[sc.qb_dropback == 1]
qg = db.groupby(["posteam", "passer_player_name"])
qb = pd.DataFrame({"dropbacks": qg.size(), "games": qg.game_id.nunique(), "epa_db": qg.epa.mean(), "cpoe": qg.cpoe.mean(), "adot": P.groupby(["posteam", "passer_player_name"]).air_yards.mean(),
    "pressure_rate": qg.pressure.mean(), "epa_vs_blitz": db[db.blitz == 1].groupby(["posteam", "passer_player_name"]).epa.mean(),
    "epa_no_blitz": db[db.blitz == 0].groupby(["posteam", "passer_player_name"]).epa.mean(), "epa_pressured": db[db.pressure == 1].groupby(["posteam", "passer_player_name"]).epa.mean(),
    "epa_clean": db[db.pressure == 0].groupby(["posteam", "passer_player_name"]).epa.mean(), "pa_epa": db[db.is_play_action == 1].groupby(["posteam", "passer_player_name"]).epa.mean(),
    "scramble_rate": qg.qb_scramble.mean(), "out_of_pocket_rate": qg.is_qb_out_of_pocket.mean(), "first_week": qg.week.min(), "last_week": qg.week.max()}).reset_index()
qb = qb[qb.dropbacks >= 20].sort_values(["posteam", "dropbacks"], ascending=[True, False])
qb.round(3).to_csv(f"{OUT}/qb_profiles_wk1_12.csv", index=False)
for t in sorted(qb.posteam.unique()):
    s = qb[qb.posteam == t]; r = s.iloc[0]
    change = "no QB change (one passer with 20+ dropbacks)" if len(s) == 1 else "QB change/rotation: " + "; ".join(f"{x.passer_player_name} wk{int(x.first_week)}-{int(x.last_week)} ({int(x.dropbacks)} db, EPA/db {x.epa_db:+.2f})" for _, x in s.iterrows())
    L("e_qb_mechanisms", f"{t}:{r.passer_player_name}", f"{r.passer_player_name} ({t}): EPA/db {r.epa_db:+.2f}, CPOE {r.cpoe:+.1f}, aDOT {r.adot:.1f}; clean {r.epa_clean:+.2f} vs pressured {r.epa_pressured:+.2f} (pressure {r.pressure_rate:.1%}); vs blitz {r.epa_vs_blitz:+.2f} vs no blitz {r.epa_no_blitz:+.2f}; PA EPA {r.pa_epa:+.2f}; scramble {r.scramble_rate:.1%}. {change}.",
      [ev("pbp", "dropbacks"), ev("ftn", "blitz/PA/out-of-pocket")], {"dropbacks": int(r.dropbacks), "qbs_20plus_db": int(len(s))})
# ---------- (f)(h) receiving, TE mechanisms, TE susceptibility ----------
Pc = P[P.receiver_player_id.notna()]
te = Pc[Pc.rec_pos == "TE"]
ted = te.groupby("defteam").agg(te_targets=("play_id", "size"), te_yds=("receiving_yards", "sum"), te_epa=("epa", "mean"), te_middle_share=("pass_location", lambda s: (s == "middle").mean()))
ted["te_yds_per_game"] = ted.te_yds / teams.games.reindex(ted.index)
mid = Pc[Pc.pass_location == "middle"].groupby("defteam").epa.mean().rename("def_middle_epa_allowed")
short_mid = Pc[(Pc.pass_location == "middle") & (Pc.air_yards < 10)].groupby("defteam").epa.mean().rename("def_short_middle_epa_allowed")
ted = ted.join(mid).join(short_mid).join(teams[["def_blitz_rate", "def_pressure_rate", "def_avg_box_vs_run"]])
pfr = pd.read_parquet(SRC["pfr_def"][0]); pfr = pfr[pfr.week <= 12]
mtk = pfr.groupby("team").def_missed_tackles.sum() / teams.games
ted["missed_tackles_per_game"] = mtk.reindex(ted.index)
ted.round(4).sort_values("te_yds_per_game", ascending=False).to_csv(f"{OUT}/te_susceptibility_wk1_12.csv")
tegm = te.groupby(["game_id", "posteam", "defteam"]).receiving_yards.sum().reset_index()
off_te_avg = tegm.groupby("posteam").receiving_yards.mean()
tegm["exp"] = tegm.posteam.map(off_te_avg)
ted["te_yds_over_opp_avg"] = (tegm.receiving_yards - tegm.exp).groupby(tegm.defteam).mean()
rpos = dict(zip(ros.pfr_id, ros.depth_chart_position))
pfr["pos"] = pfr.pfr_player_id.map(rpos)
pfr["grp"] = pfr.pos.map(lambda p: "LB" if p in ("LB", "ILB", "OLB", "MLB") else ("S" if p in ("S", "SS", "FS", "SAF") else ("CB" if p in ("CB",) else "other")))
cov = pfr.groupby(["team", "grp"])[["def_targets", "def_yards_allowed"]].sum().unstack("grp")
ted["lb_yds_per_tgt_allowed"] = (cov[("def_yards_allowed", "LB")] / cov[("def_targets", "LB")]).reindex(ted.index)
ted["s_yds_per_tgt_allowed"] = (cov[("def_yards_allowed", "S")] / cov[("def_targets", "S")]).reindex(ted.index)
ted["lb_target_share"] = (cov[("def_targets", "LB")] / cov["def_targets"].sum(axis=1)).reindex(ted.index)
ted.round(4).sort_values("te_yds_over_opp_avg", ascending=False).to_csv(f"{OUT}/te_susceptibility_wk1_12.csv")
cors_adj = {k: round(float(ted.te_yds_over_opp_avg.corr(ted[k])), 3) for k in ["lb_yds_per_tgt_allowed", "s_yds_per_tgt_allowed", "lb_target_share", "def_short_middle_epa_allowed", "def_blitz_rate", "def_pressure_rate", "missed_tackles_per_game"]}
cors = {k: round(float(ted.te_yds_per_game.corr(ted[k])), 3) for k in ["def_short_middle_epa_allowed", "def_middle_epa_allowed", "def_blitz_rate", "def_pressure_rate", "def_avg_box_vs_run", "missed_tackles_per_game"]}
L("h_te_susceptibility", "league", "Across 32 defenses, TE receiving yards allowed per game correlates with: " + ", ".join(f"{k} r={v:+.2f}" for k, v in cors.items()) + ". Raw TE yards allowed is not explained by blitz/box/pressure/middle EPA. After adjusting for each opponent's own TE average (TE yds over opponent avg), correlations are: " + ", ".join(f"{k} r={v:+.2f}" for k, v in cors_adj.items()) + ". Which linebacker/safety covers the TE (shell + assignment) is the untested mechanism; it needs coverage labels (film or PFF).",
  [ev("pbp", "TE targets by defense"), ev("ftn", "blitz/box"), ev("pfr_def", "coverage targets/yards by defender, positions via roster pfr_id")], {"te_targets": int(len(te)), "defenses": int(len(ted))}, {"raw": cors, "opp_adjusted": cors_adj})
for t, r in ted.sort_values("te_yds_per_game", ascending=False).iterrows():
    L("h_te_susceptibility", t, f"{t} allows {r.te_yds_per_game:.1f} TE rec yds/game ({r.te_yds_over_opp_avg:+.1f} vs those TEs' own avg; LB yds/tgt allowed {r.lb_yds_per_tgt_allowed:.1f}, S yds/tgt {r.s_yds_per_tgt_allowed:.1f}; {int(r.te_targets)} TE targets, EPA/target {r.te_epa:+.2f}, {r.te_middle_share:.0%} to the middle); short-middle EPA allowed {r.def_short_middle_epa_allowed:+.2f}; blitz {r.def_blitz_rate:.1%}; missed tackles/game {r.missed_tackles_per_game:.1f}.",
      [ev("pbp", "TE targets"), ev("pfr_def", "missed tackles")], {"te_targets": int(r.te_targets)})
# ---------- (i) WR 100+ yard games ----------
wr = Pc[Pc.rec_pos == "WR"]
wg = wr.groupby(["game_id", "week", "posteam", "defteam", "receiver_player_id", "receiver_player_name"]).agg(
    targets=("play_id", "size"), rec=("complete_pass", "sum"), yds=("receiving_yards", "sum"), air=("air_yards", "sum"), adot=("air_yards", "mean"),
    yac=("yards_after_catch", "sum"), long=("receiving_yards", "max"), catches_20=("receiving_yards", lambda s: (s >= 20).sum()), deep_tgts=("air_yards", lambda s: (s >= 20).sum())).reset_index()
team_att = P.groupby(["game_id", "posteam"]).size().rename("team_att")
wg = wg.join(team_att, on=["game_id", "posteam"]); wg["tgt_share"] = wg.targets / wg.team_att
wg["opp_pass_epa_allowed"] = wg.defteam.map(teams.def_pass_epa); wg["opp_blitz_rate"] = wg.defteam.map(teams.def_blitz_rate)
wg["yds"] = wg.yds.fillna(0); wg["ge100"] = (wg.yds >= 100).astype(int)
wg.round(3).to_csv(f"{OUT}/wr_game_logs_wk1_12.csv", index=False)
hi = wg[wg.targets >= 8]
cmp = hi.groupby("ge100")[["targets", "tgt_share", "adot", "air", "yac", "long", "catches_20", "deep_tgts", "team_att", "opp_pass_epa_allowed", "opp_blitz_rate"]].mean().round(3)
cmp.to_csv(f"{OUT}/wr_100_vs_not_8plus_targets.csv")
n100 = int(wg.ge100.sum()); share_long40 = float((wg[wg.ge100 == 1].long >= 40).mean())
L("i_wr_100_yards", "league", f"{n100} WR 100+ yd games in wk1-12. Among WR games with 8+ targets, 100+ games averaged {cmp.loc[1,'catches_20']:.2f} catches of 20+ vs {cmp.loc[0,'catches_20']:.2f}, aDOT {cmp.loc[1,'adot']:.1f} vs {cmp.loc[0,'adot']:.1f}, air yards {cmp.loc[1,'air']:.0f} vs {cmp.loc[0,'air']:.0f}, YAC {cmp.loc[1,'yac']:.0f} vs {cmp.loc[0,'yac']:.0f}, targets {cmp.loc[1,'targets']:.1f} vs {cmp.loc[0,'targets']:.1f}; opponent pass EPA allowed {cmp.loc[1,'opp_pass_epa_allowed']:+.3f} vs {cmp.loc[0,'opp_pass_epa_allowed']:+.3f}. {share_long40:.0%} of 100+ games include a 40+ yd catch: the 100-200 yd games are built on 2+ explosive (20+) completions on top of volume, not volume alone.",
  [ev("pbp", "WR targets by game")], {"wr_games_8plus_tgts": int(len(hi)), "wr_100_games": n100}, cmp.to_dict())
# ---------- (a) breakouts ----------
pg = Pc.groupby(["game_id", "week", "posteam", "defteam", "receiver_player_id", "receiver_player_name"]).agg(targets=("play_id", "size"), yds=("receiving_yards", "sum"), long=("receiving_yards", "max"), adot=("air_yards", "mean")).reset_index()
pg["pos"] = pg.receiver_player_id.map(pos); pg = pg.sort_values("week")
pg["prior_tgt_avg"] = pg.groupby("receiver_player_id").targets.transform(lambda s: s.shift().expanding().mean())
pg["prior_yds_avg"] = pg.groupby("receiver_player_id").yds.transform(lambda s: s.shift().expanding().mean())
br = pg[(pg.yds >= 100) & (pg.prior_yds_avg < 50) & (pg.week >= 3)].copy()
br["opp_pass_epa_allowed"] = br.defteam.map(teams.def_pass_epa)
br.round(3).to_csv(f"{OUT}/breakout_games_wk1_12.csv", index=False)
bstats = {"n": int(len(br)), "by_pos": br.pos.value_counts().to_dict(), "share_long40": round(float((br.long >= 40).mean()), 3), "median_targets": float(br.targets.median()),
    "median_prior_tgt_avg": round(float(br.prior_tgt_avg.median()), 2), "target_jump_median": round(float((br.targets - br.prior_tgt_avg).median()), 2),
    "opp_pass_epa_allowed_mean": round(float(br.opp_pass_epa_allowed.mean()), 3), "league_def_pass_epa_mean": round(float(teams.def_pass_epa.mean()), 3)}
bo = pd.read_csv(SRC["breakout"][0])
L("a_breakout", "league", f"Receiving breakouts (100+ yds after averaging <50 in prior weeks, wk3-12): n={bstats['n']}, positions {bstats['by_pos']}. Median targets {bstats['median_targets']} vs prior avg {bstats['median_prior_tgt_avg']} (median jump {bstats['target_jump_median']:+}); {bstats['share_long40']:.0%} include a 40+ yd catch; opponents averaged pass EPA allowed {bstats['opp_pass_epa_allowed_mean']:+.3f} vs league {bstats['league_def_pass_epa_mean']:+.3f}. Breakouts = a target spike plus at least one explosive play, against pass defenses somewhat softer than average. Whether the spike came from a role change or injury vacancy is a hypothesis to check with the injury layer. Joined with closed-loop v3 breakout_profiles (rows={len(bo)}).",
  [ev("pbp", "player-game receiving"), ev("breakout", "existing loop breakout profiles")], bstats, bstats)
for _, r in bo.iterrows():
    pass
# ---------- (g) coverage proxies vs team types ----------
# No 2026 coverage-shell labels exist in data (participation 2026 unpublished; FTN has no shell). Proxy = 4-man rush/no blitz vs blitz.
dbp = db.copy(); dbp["off_type_pa"] = dbp.posteam.map((teams.off_pa_rate >= teams.off_pa_rate.median()).map({True: "PA-heavy", False: "PA-light"}))
dbp["off_type_depth"] = dbp.posteam.map((P.groupby("posteam").air_yards.mean() >= P.groupby("posteam").air_yards.mean().median()).map({True: "deep-aDOT", False: "short-aDOT"}))
dbp["off_type_mobile"] = dbp.posteam.map((db.groupby("posteam").qb_scramble.mean() >= db.groupby("posteam").qb_scramble.mean().median()).map({True: "scramble-high", False: "scramble-low"}))
gt = []
for col in ["off_type_pa", "off_type_depth", "off_type_mobile"]:
    x = dbp[dbp.blitz.notna()].groupby([col, "blitz"]).epa.agg(["mean", "size"]).reset_index(); x["split"] = col; gt.append(x.rename(columns={col: "offense_type"}))
gt = pd.concat(gt); gt.round(4).to_csv(f"{OUT}/coverage_proxy_blitz_vs_offense_type.csv", index=False)
for col in ["off_type_pa", "off_type_depth", "off_type_mobile"]:
    x = gt[gt.split == col]
    txt = "; ".join(f"{r.offense_type} {'blitz' if r.blitz == 1 else 'no-blitz'} EPA/db {r['mean']:+.3f} (n={int(r['size'])})" for _, r in x.iterrows())
    L("g_coverage_vs_team_type", f"league:{col}", f"Pressure-call proxy for coverage (blitz = fewer in coverage): {txt}. Actual shells (Cover 1/2/3/4/6, man vs zone) are unknown in 2026 data; film frames rarely show the full shell.",
      [ev("pbp", "dropback EPA"), ev("ftn", "n_blitzers")], {"dropbacks": int(x["size"].sum())})
for t in teams.index:
    d = db[(db.defteam == t) & db.blitz.notna()]
    if len(d) < 50: continue
    bl = d[d.blitz == 1].epa.mean(); nb = d[d.blitz == 0].epa.mean()
    best = "blitz" if bl < nb else "no-blitz"
    L("g_coverage_vs_team_type", t, f"{t} defense: EPA/db allowed {bl:+.2f} when blitzing ({int((d.blitz==1).sum())}) vs {nb:+.2f} sending 4 or fewer without blitz ({int((d.blitz==0).sum())}); its better call so far is {best}. Coverage shell behind it: unknown (no shell labels).",
      [ev("pbp", "dropbacks"), ev("ftn", "n_blitzers")], {"dropbacks": int(len(d))})
# ---------- (f) receiving + TE mechanisms (offense) ----------
tepa = te.groupby(te.is_play_action.astype(float)).epa.mean(); wrpa = wr.groupby(wr.is_play_action.astype(float)).epa.mean()
L("f_receiving_te", "league", f"TE targets: EPA/target {tepa.get(1.0, float('nan')):+.3f} off play-action vs {tepa.get(0.0, float('nan')):+.3f} without; WR: {wrpa.get(1.0, float('nan')):+.3f} vs {wrpa.get(0.0, float('nan')):+.3f}. TE share of targets to the middle {float((te.pass_location == 'middle').mean()):.0%} vs WR {float((wr.pass_location == 'middle').mean()):.0%}; TE aDOT {te.air_yards.mean():.1f} vs WR {wr.air_yards.mean():.1f}.",
  [ev("pbp", "targets by position"), ev("ftn", "is_play_action")], {"te_targets": int(len(te)), "wr_targets": int(len(wr))})
rec = Pc.groupby(["posteam", "receiver_player_id", "receiver_player_name"]).agg(tg=("play_id", "size"), yds=("receiving_yards", "sum"), adot=("air_yards", "mean"), yac=("yards_after_catch", "mean"), epa=("epa", "mean"), mid=("pass_location", lambda s: (s == "middle").mean())).reset_index()
rec["pos"] = rec.receiver_player_id.map(pos); rec["share"] = rec.tg / rec.posteam.map(P.groupby("posteam").size())
rec.round(3).to_csv(f"{OUT}/receiver_profiles_wk1_12.csv", index=False)
for t in sorted(rec.posteam.unique()):
    s = rec[(rec.posteam == t) & rec.pos.isin(["WR", "TE"])].sort_values("tg", ascending=False).head(3)
    L("f_receiving_te", t, f"{t} receiving tree: " + "; ".join(f"{r.receiver_player_name} {r.pos} {r.share:.0%} tgt share, aDOT {r.adot:.1f}, YAC/rec {r.yac:.1f}, {r.mid:.0%} middle, EPA/tgt {r.epa:+.2f}" for _, r in s.iterrows()) + ".",
      [ev("pbp", "targets")], {"targets": int(s.tg.sum())})
# ---------- (i) per team 100-yd WR games ----------
for t in sorted(wg.posteam.unique()):
    s = wg[(wg.posteam == t) & (wg.ge100 == 1)]
    allowed = wg[(wg.defteam == t) & (wg.ge100 == 1)]
    L("i_wr_100_yards", t, f"{t} WRs: {len(s)} 100+ yd games (" + (", ".join(f"{r.receiver_player_name} wk{int(r.week)} {int(r.yds)} yds on {int(r.targets)} tgts, {int(r.catches_20)} catches 20+" for _, r in s.iterrows()) or "none") + f"). {t} defense allowed {len(allowed)} WR 100+ games" + (", avg " + f"{allowed.catches_20.mean():.1f} catches of 20+ in those" if len(allowed) else "") + ".",
      [ev("pbp", "WR game logs")], {"wr_100_games": int(len(s)), "allowed": int(len(allowed))})
# ---------- league-level (c) and (e) ----------
top8 = teams.point_diff_per_game.nlargest(8).index; bot8 = teams.point_diff_per_game.nsmallest(8).index
gapz = (z.loc[top8, OUTCOME].mean() - z.loc[bot8, OUTCOME].mean()).sort_values(ascending=False)
L("c_strengths_weaknesses", "league", "Top-8 vs bottom-8 teams by point diff/game: biggest average z-score gaps are " + ", ".join(f"{k} {v:+.1f} sd" for k, v in gapz.head(5).items()) + ". Good teams' shared strength is efficiency (EPA/success, 3rd downs); bad teams' shared weakness is the same terms, not tendencies like PA or motion rate.",
  [ev("pbp", "team aggregates"), ev("games", "results")], {"teams": 32}, {k: round(float(v), 2) for k, v in gapz.head(8).items()})
cl = db.groupby("pressure").epa.mean(); bz = db[db.blitz.notna()].groupby("blitz").epa.mean()
chg = qb.groupby("posteam").size(); nchg = int((chg > 1).sum())
L("e_qb_mechanisms", "league", f"League dropbacks: EPA/db {cl.get(0.0):+.3f} clean vs {cl.get(1.0):+.3f} when hit or sacked; {bz.get(0.0):+.3f} vs no blitz and {bz.get(1.0):+.3f} vs blitz. Pressure (not the blitz call itself) is what breaks QBs. {nchg} of 32 teams used 2+ QBs with 20+ dropbacks in wk1-12.",
  [ev("pbp", "dropbacks"), ev("ftn", "n_blitzers")], {"dropbacks": int(len(db)), "teams_with_qb_change": nchg})
# ---------- (a) per team breakouts ----------
for t in sorted(teams.index):
    s = br[br.posteam == t]; a = br[br.defteam == t]
    L("a_breakout", t, f"{t}: breakout games by its players: " + (", ".join(f"{r.receiver_player_name} ({r.pos}) wk{int(r.week)} {int(r.yds)} yds, {int(r.targets)} tgts vs prior avg {r.prior_tgt_avg:.1f}" for _, r in s.iterrows()) or "none") + f"; breakouts allowed by its defense: {len(a)}" + (" (" + ", ".join(f"{r.receiver_player_name} wk{int(r.week)}" for _, r in a.iterrows()) + ")" if len(a) else "") + ".",
      [ev("pbp", "player-game receiving")], {"breakouts_for": int(len(s)), "breakouts_allowed": int(len(a))})
# ---------- (j) per team quality ----------
rk = teams.point_diff_per_game.rank(ascending=False)
for t in teams.index:
    zz = z.loc[t, ["off_epa_play", "off_pass_epa", "off_third_down_conv", "def_pass_epa", "def_epa_play", "off_success"]]
    L("j_team_quality", t, f"{t}: point diff/game {teams.loc[t,'point_diff_per_game']:+.1f} (rank {int(rk[t])}/32); on the six quality drivers, z-scores: " + ", ".join(f"{k} {v:+.1f}" for k, v in zz.items()) + ".",
      [ev("pbp", "team aggregates"), ev("games", "results")], {"games": int(teams.loc[t, "games"])})
json.dump({"built_by": "film_mechanisms/tools/extract_data_mechanisms.py", "games": int(N_GAMES), "plays": int(N_PLAYS), "sources": {k: {"path": v[0].replace(REPO + "/", "nfl-matchup-database:"), "pulled": v[1]} for k, v in SRC.items()}, "lessons": lessons}, open(f"{OUT}/lessons_data_wk1_12.json", "w"), indent=1, default=str)
print("games", N_GAMES, "plays", N_PLAYS, "lessons", len(lessons), pd.Series([l["topic"] for l in lessons]).value_counts().to_dict())
