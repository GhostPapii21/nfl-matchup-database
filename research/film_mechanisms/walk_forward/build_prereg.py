#!/usr/bin/env python3
"""Build + freeze the walk-forward pre-registration (wk14+) for every quarantined film/data mechanism lesson.
refs NFL-98/99/100. Shadow only: grading never changes sim_v7, weights, formulas, calibration, projection_ready or protocol files."""
import hashlib, json, os, sys, time, collections
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); FM = os.path.dirname(HERE); sys.path.insert(0, HERE)
import wf_metrics as W
REPO = os.environ.get("NFL_REPO", "/workspace/wt-film-merge-20261210"); NV = f"{REPO}/data/historical/nflverse"
SRC = {"pbp": ("pbp_2026_w1_13_pulled_20261208T1827ET.parquet", "2026-12-08 6:27 PM ET"), "ftn": ("ftn_charting_2026_pulled_20261210T0428Z.parquet", "2026-12-09 11:28 PM ET"),
       "roster": ("roster_weekly_2026_pulled_20261210T0428Z.parquet", "2026-12-09 11:28 PM ET"), "games": ("games_2026_pulled_20261210T0428Z.csv", "2026-12-09 11:28 PM ET")}
pbp = pd.read_parquet(f"{NV}/{SRC['pbp'][0]}"); ftn = pd.read_parquet(f"{NV}/{SRC['ftn'][0]}"); ros = pd.read_parquet(f"{NV}/{SRC['roster'][0]}"); games = pd.read_csv(f"{NV}/{SRC['games'][0]}")
B = W.compute(pbp, ftn, ros, games, list(range(1, 13))); T = B["teams"]; LG = B["league"]
LOWER_BETTER = {"def_epa_play", "def_pass_epa", "def_rush_epa", "def_success", "def_third_down_conv", "off_pressure_rate", "rb_ypc_allowed", "te_yds_allowed_pg", "wr100_allowed_pg"}
lessons = json.load(open(f"{FM}/data_layer/lessons_data_wk1_12.json"))["lessons"] + json.load(open(f"{FM}/film_lessons_wk1_12.json"))["lessons"]
by = collections.defaultdict(list)
for l in lessons:
    sc = l["scope"]; team = sc.split(":")[0].split("_vs_")[0]
    by[(l["topic"], "league" if sc.startswith("league") else ("DAL_vs_LA" if "_vs_" in sc else team))].append(l["lesson_id"])
P = []
def add(pid, topic, scope, kind, spec, baseline, rule):
    P.append({"prediction_id": pid, "topic": topic, "scope": scope, "kind": kind, "spec": spec, "baseline_wk1_12": baseline, "pass_rule": rule, "lesson_ids": by.get((topic, scope), [])})
LR = "direction must hold on all wk14+ REG games graded so far; final verdict after wk18; min sample in spec"
add("e_league_pressure", "e_qb_mechanisms", "league", "league_compare", {"a": "epa_clean", "op": ">", "b": "epa_pressured", "min": {"n_dropbacks": 1000}}, {k: LG[k] for k in ("epa_clean", "epa_pressured")}, LR)
add("g_league_blitz", "g_coverage_vs_team_type", "league", "league_compare", {"a": "epa_noblitz", "op": ">", "b": "epa_blitz", "min": {"n_dropbacks": 1000}}, {k: LG[k] for k in ("epa_noblitz", "epa_blitz")}, LR)
add("b_league_box", "b_rb_production", "league", "league_compare", {"a": "rb_ypc_light", "op": ">", "b": "rb_ypc_heavy7", "min": {"n_rb_carries": 800}}, {k: LG[k] for k in ("rb_ypc_light", "rb_ypc_heavy7")}, LR)
add("i_league_explosive", "i_wr_100_yards", "league", "league_compare", {"a": "wr100_c20_8tgt", "op": ">", "b": "wrnot100_c20_8tgt", "min": {"n_wr100": 15}}, {k: LG[k] for k in ("wr100_c20_8tgt", "wrnot100_c20_8tgt")}, LR)
add("i_league_long40", "i_wr_100_yards", "league", "league_threshold", {"a": "wr100_share_long40", "op": ">=", "value": 0.40, "min": {"n_wr100": 15}}, {"wr100_share_long40": LG["wr100_share_long40"]}, LR)
add("j_league_corr", "j_team_quality", "league", "league_threshold", {"a": "r_offepa_pointdiff", "op": ">=", "value": 0.50, "min": {"weeks": 3}}, {"r_offepa_pointdiff": LG["r_offepa_pointdiff"]}, LR)
add("d_league_togo", "d_defense_scheme", "league", "league_threshold", {"a": "r_def3rd_togo", "op": "<", "value": 0.0, "min": {"weeks": 3}}, {"r_def3rd_togo": LG["r_def3rd_togo"]}, LR)
add("j_DAL_vs_LA", "j_team_quality", "DAL_vs_LA", "pair_compare", {"metric": "def_epa_play", "better": "LA", "worse": "DAL", "lower_better": True, "min": {"games_each": 3}}, {"DAL": float(T.loc["DAL", "def_epa_play"]), "LA": float(T.loc["LA", "def_epa_play"])}, LR)
med = sorted(T.point_diff_pg.items(), key=lambda x: -x[1]); top8 = [t for t, _ in med[:8]]; bot8 = [t for t, _ in med[-8:]]
add("c_league_top8", "c_strengths_weaknesses", "league", "group_compare", {"metric": "off_epa_play", "group_a": top8, "op": ">", "group_b": bot8, "min": {"games_each": 3}}, {"top8": top8, "bot8": bot8}, LR)
add("a_league_soft_defense", "a_breakout", "league", "breakout_split", {"def_pass_epa_median_wk1_12": float(T.def_pass_epa.median()), "def_pass_epa_wk1_12": {k: float(v) for k, v in T.def_pass_epa.items()},
    "definition": "receiver game with 100+ rec yds whose prior 2026 average (all earlier REG weeks, >=3 games) was <50 yds", "op": "rate vs opponents above median > rate vs opponents at/below median", "min": {"eligible_games_each": 100}}, None, LR)
add("h_league_null", "h_te_susceptibility", "league", "league_null", {"a": "te_yds_allowed_pg", "b": "def_pressure_rate", "op": "abs(corr)<", "value": 0.30, "min": {"weeks": 3}}, None, "null result persists if |corr| < 0.30 across 32 defenses on wk14+")
add("f_league_top_target", "f_receiving_te", "league", "share_threshold", {"of": "f_<TEAM>_top_target", "op": ">=", "value": 0.50}, None, "share of testable teams whose wk1-12 top target is still top in wk14+ >= 0.50")
def side(team, metric, kind="median"):
    ref = float(T[metric].median()); v = float(T.loc[team, metric])
    better = (v < ref) if metric in LOWER_BETTER else (v > ref)
    return {"metric": metric, "team_wk1_12": v, "league_median_wk1_12": ref, "predicted": "better_than_median" if better else "worse_than_median", "lower_better": metric in LOWER_BETTER}
sw = {r["team"]: r for r in json.load(open(f"{FM}/data_layer/team_strengths_weaknesses.json"))}
TOPIC_RULE = "per-team: hit if predicted side of the wk14+ league median holds (min 3 wk14+ games). Topic passes at final if hit rate >= 0.60 over testable teams AND one-sided binomial p <= 0.10 vs 0.5."
for t in sorted(T.index):
    s = next((m for m, _, _ in sw[t]["strengths"] if m in T.columns), "off_epa_play"); w = next((m for m, _, _ in sw[t]["weaknesses"] if m in T.columns), "def_epa_play")
    add(f"c_{t}_strength", "c_strengths_weaknesses", t, "team_side", {**side(t, s), "min": {"games": 3}}, None, TOPIC_RULE)
    add(f"c_{t}_weakness", "c_strengths_weaknesses", t, "team_side", {**side(t, w), "min": {"games": 3}}, None, TOPIC_RULE)
    add(f"d_{t}_third", "d_defense_scheme", t, "team_side", {**side(t, "def_third_down_conv"), "min": {"games": 3}}, None, TOPIC_RULE)
    add(f"h_{t}_te", "h_te_susceptibility", t, "team_side", {**side(t, "te_yds_allowed_pg"), "min": {"games": 3}}, None, TOPIC_RULE)
    add(f"i_{t}_wr100", "i_wr_100_yards", t, "team_side", {**side(t, "wr100_allowed_pg"), "min": {"games": 3}}, None, TOPIC_RULE)
    add(f"a_{t}_passdef", "a_breakout", t, "team_side", {**side(t, "def_pass_epa"), "min": {"games": 3}}, None, TOPIC_RULE)
    add(f"j_{t}_pointdiff", "j_team_quality", t, "team_sign", {"metric": "point_diff_pg", "team_wk1_12": float(T.loc[t, "point_diff_pg"]), "predicted": "positive" if T.loc[t, "point_diff_pg"] > 0 else "non_positive", "min": {"games": 3}}, None, TOPIC_RULE.replace("side of the wk14+ league median", "sign of point diff/game"))
    eb, en = T.loc[t, "def_epa_blitz"], T.loc[t, "def_epa_noblitz"]
    add(f"g_{t}_call", "g_coverage_vs_team_type", t, "team_call", {"better_call_wk1_12": "blitz" if eb < en else "no_blitz", "epa_blitz": float(eb), "epa_noblitz": float(en), "min": {"dropbacks_each_side": 30}}, None, TOPIC_RULE.replace("predicted side of the wk14+ league median holds", "the same call still allows lower EPA/db"))
    rb = B["rb"][B["rb"].posteam == t].sort_values("car", ascending=False).head(1)
    if len(rb):
        r = rb.iloc[0]; lgy = LG["rb_ypc_light"] * 0 + float(B["rb"].assign(y=B["rb"].ypc * B["rb"].car).y.sum() / B["rb"].car.sum())
        add(f"b_{t}_leadrb", "b_rb_production", t, "player_side", {"group": "rb", "team": t, "player": r.rusher_player_name, "metric": "ypc", "player_wk1_12": float(r.ypc), "league_rb_ypc_wk1_12": lgy, "predicted": "above_league" if r.ypc > lgy else "at_or_below_league", "min": {"carries": 25}}, None, TOPIC_RULE.replace("predicted side of the wk14+ league median", "player above/below the wk14+ league RB ypc"))
    qb = B["qb"][B["qb"].posteam == t].sort_values("db", ascending=False).head(1)
    if len(qb):
        q = qb.iloc[0]; lgq = float(B["qb"].assign(e=B["qb"].epa * B["qb"].db).e.sum() / B["qb"].db.sum())
        add(f"e_{t}_qb", "e_qb_mechanisms", t, "player_side", {"group": "qb", "team": t, "player": q.passer_player_name, "metric": "epa_db", "player_wk1_12": float(q.epa), "league_epa_db_wk1_12": lgq, "predicted": "above_league" if q.epa > lgq else "at_or_below_league", "min": {"dropbacks": 40}}, None, TOPIC_RULE.replace("predicted side of the wk14+ league median", "QB above/below the wk14+ league EPA/db"))
    if t in B["top_target"].index:
        add(f"f_{t}_top_target", "f_receiving_te", t, "top_target", {"team": t, "player": B["top_target"][t], "predicted": "still team's most-targeted player in wk14+", "min": {"games": 3}}, None, TOPIC_RULE.replace("predicted side of the wk14+ league median holds", "same player is still the team's most-targeted"))
covered = {lid for p in P for lid in p["lesson_ids"]}
uncovered = [l["lesson_id"] for l in lessons if l["lesson_id"] not in covered]
body = {"name": "PREREG_WALK_FORWARD_WK14", "version": "1.0", "refs": ["NFL-98", "NFL-99", "NFL-100"], "mode": "shadow_only",
    "approved_by": "Rico, Dec 10 2026 9:28 AM ET ('test those lessons walk forward from week 14')",
    "test_window": {"season": 2026, "weeks": "14-18 REG", "first_kickoff": "Thu Dec 10 2026 8:15 PM ET (MIN@NE)"},
    "baseline_sources": {k: {"file": f"nfl-matchup-database:data/historical/nflverse/{v[0]}", "pulled": v[1]} for k, v in SRC.items()},
    "grading_sources": {"pbp": "https://github.com/nflverse/nflverse-data/releases/download/pbp/play_by_play_2026.parquet", "ftn": "https://github.com/nflverse/nflverse-data/releases/download/ftn_charting/ftn_charting_2026.parquet",
        "roster": "https://github.com/nflverse/nflverse-data/releases/download/weekly_rosters/roster_weekly_2026.parquet", "games": "https://raw.githubusercontent.com/nflverse/nfldata/master/data/games.csv"},
    "metric_code": "walk_forward/wf_metrics.py (sha256 below)", "metric_code_sha256": hashlib.sha256(open(f"{HERE}/wf_metrics.py", "rb").read()).hexdigest(),
    "rules": ["Weeks 14+ only; week 13 is excluded from grading (neither baseline nor test).", "Missing data = not_testable, never a miss or a hit.", "Passing makes a lesson ELIGIBLE for Rico's approval in APPROVALS.json; it never auto-applies.", "Film lessons are graded through the team/topic prediction that lists their lesson_id.", "No change to this file after freeze; any addition goes in a separate hashed addendum frozen before the games it covers."],
    "lessons_total": len(lessons), "lessons_covered": len(covered), "lessons_not_testable_ids": uncovered, "predictions": P}
canon = json.dumps(body, sort_keys=True, separators=(",", ":"), default=float)
sha = hashlib.sha256(canon.encode()).hexdigest()
frozen = time.strftime("%Y-%m-%d %H:%M:%S %Z")
out = {"frozen_at_et": frozen, "body_sha256": sha, "body": json.loads(canon)}
os.makedirs(f"{HERE}", exist_ok=True)
json.dump(out, open(f"{HERE}/PREREG_WALK_FORWARD_WK14.json", "w"), indent=1, sort_keys=True)
open(f"{HERE}/PREREG_WALK_FORWARD_WK14.sha256", "w").write(f"{sha}  body (canonical json, sort_keys, compact)\nfrozen_at_et {frozen}\n")
print("predictions", len(P), "lessons covered", len(covered), "/", len(lessons), "uncovered", len(uncovered), "sha", sha, frozen)
