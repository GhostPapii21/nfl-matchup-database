"""Does FanDuel price injuries in receiving props? 2024-25, closing lines (~14 min before kickoff).

1. Will he play? P(active) for WR/TE/RB listed Questionable/Doubtful, by final practice status and injury type.
2. If he plays: targets and snap share vs his own season-to-date baseline, against unlisted players (control).
3. Does the line price it? Over hit rate, ROI both sides, and "line vs our baseline projection" for Q-and-played props.
4. A key WR/TE (>= 20% target share) Out/Doubtful: teammates' target change, and whether FanDuel raises their lines enough.
CIs: 90% game-cluster bootstrap (B=2000). Writes injury_results.json.
"""
import json
from pathlib import Path
import numpy as np, pandas as pd

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
NV = ROOT / "data/historical/nflverse"
rng = np.random.default_rng(3); B = 2000
def norm(s): return " ".join(str(s).lower().replace(".", "").replace("'", "").replace(" jr", "").replace(" sr", "").replace(" iii", "").replace(" ii", "").split())
def ci(x, g):
    df = pd.DataFrame({"x": np.asarray(x, float), "g": np.asarray(g)}).dropna().groupby("g").x.agg(["sum", "count"])
    s, n = df["sum"].values, df["count"].values
    if len(s) < 5: return None
    ix = rng.integers(0, len(s), (B, len(s))); v = s[ix].sum(1) / n[ix].sum(1)
    return [round(float(np.percentile(v, 5)), 3), round(float(np.percentile(v, 95)), 3)]
pay = lambda a: np.where(a > 0, a / 100, 100 / -np.minimum(a, -100))
res = {}

# ---------- 1. will he play? (all WR/TE/RB injury listings, not only props) ----------
inj = pd.concat([pd.read_parquet(NV / "injuries/injuries_2024_pulled_20261113T0717Z.parquet"), pd.read_parquet(NV / "injuries_2025.parquet")])
inj = inj[(inj.game_type == "REG") & inj.position.isin(["WR", "TE", "RB"]) & inj.report_status.isin(["Questionable", "Doubtful"])]
inj = inj.drop_duplicates(["season", "week", "gsis_id"], keep="last")
sn = pd.concat([pd.read_parquet(NV / "snap_counts_2024.parquet"), pd.read_parquet(NV / "snaps_2025.parquet")])
sn = sn[(sn.game_type == "REG") & (sn.offense_snaps > 0)]; sn["nm"] = sn.player.map(norm)
inj["nm"] = inj.full_name.map(norm)
played = set(zip(sn.season, sn.week, sn.team, sn.nm))
inj["played"] = [(a, b, c, d) in played for a, b, c, d in zip(inj.season, inj.week, inj.team, inj.nm)]
inj["prac"] = inj.practice_status.map({"Full Participation in Practice": "FP", "Limited Participation in Practice": "LP", "Did Not Participate In Practice": "DNP"})
from injury_build import itype  # noqa: E402  (same injury buckets)
inj["inj_type"] = inj.report_primary_injury.fillna(inj.practice_primary_injury).map(itype)
p1 = {}
for (st_, pr), x in inj.groupby(["report_status", "prac"]):
    p1[f"{st_}_{pr}"] = dict(n=int(len(x)), played=round(float(x.played.mean()), 3))
for t, x in inj[inj.report_status == "Questionable"].groupby("inj_type"):
    if len(x) >= 25: p1[f"Questionable_type_{t}"] = dict(n=int(len(x)), played=round(float(x.played.mean()), 3))
res["1_will_he_play"] = p1

# ---------- props ----------
d = pd.read_csv(HERE / "injury_rows.csv")
d = d[d.actual.notna() & d.base_targets.notna() & (d.base_targets >= 2)].copy()
d["status"] = np.where(d.game_status == "Questionable", "Q_" + d.prac.fillna("na"), np.where(d.game_status.isna() & d.prac.isna(), "not_listed",
                     np.where(d.game_status.isna(), "practice_report_only_" + d.prac.fillna("na"), "other")))
d["tgt_ratio"] = d.act_targets / d.base_targets
d["snap_delta"] = d.offense_pct - d.base_offense_pct
d["line_vs_base"] = d.line / d.vf_yds.where(d.market == "receiving_yards", d.vf_rec)   # how far FanDuel shades the line below our baseline
d["act_vs_base"] = d.actual / d.vf_yds.where(d.market == "receiving_yards", d.vf_rec)
d["roi_over"] = np.where(d.actual > d.line, pay(d.over), -1.0)
d["ohit"] = (d.actual > d.line).astype(float)
d["roi_under"] = np.where(d.actual < d.line, pay(d.under), -1.0)

def block(x):
    one = x.drop_duplicates(["game_id", "player_id"])   # workload once per player-game
    return dict(props=int(len(x)), player_games=int(len(one)),
                tgt_ratio=round(float(one.tgt_ratio.mean()), 3), tgt_ratio_ci=ci(one.tgt_ratio, one.game_id),
                snap_delta=round(float(one.snap_delta.mean()), 3) if one.snap_delta.notna().any() else None,
                snap_delta_ci=ci(one.snap_delta, one.game_id),
                over_hit=round(float(x.ohit.mean()), 3), over_hit_ci=ci(x.ohit, x.game_id), book_p_over=round(float(x.p_over_nv.mean()), 3),
                roi_over=round(float(x.roi_over.mean()), 3), roi_over_ci=ci(x.roi_over, x.game_id),
                roi_under=round(float(x.roi_under.mean()), 3), roi_under_ci=ci(x.roi_under, x.game_id),
                line_vs_baseline=round(float(x.line_vs_base.median()), 3), actual_vs_baseline=round(float(x.act_vs_base.median()), 3))
two = {}
for s, x in d.groupby("status"):
    if len(x) >= 30: two[s] = block(x)
q = d[d.game_status == "Questionable"]
for t, x in q.groupby("inj_type"):
    if len(x) >= 30: two[f"Q_type_{t}"] = block(x)
two["Q_all"] = block(q)
for mk, x in q.groupby("market"): two[f"Q_all_{mk}"] = block(x)
res["2_3_questionable_who_play"] = two

# ---------- 4. key WR/TE out -> teammates ----------
four = {}
tm = d[(d.status == "not_listed")]
# practice-report-only players (no game designation) by injury type
for t, x in d[d.status.str.startswith("practice_report_only")].groupby("inj_type"):
    if len(x) >= 60: two[f"practice_only_type_{t}"] = block(x)
res["2_3_questionable_who_play"] = two
for lab, x in (("teammate_of_key_out", tm[tm.key_out_n > 0]), ("no_key_out", tm[tm.key_out_n == 0])):
    four[lab] = block(x)
    for mk, z in x.groupby("market"): four[f"{lab}_{mk}"] = block(z)
for pos, z in tm[tm.key_out_n > 0].groupby("position"):
    if len(z) >= 30: four[f"teammate_of_key_out_{pos}"] = block(z)
res["4_key_receiver_out"] = four
(HERE / "injury_results.json").write_text(json.dumps(res, indent=1, default=float))
print(json.dumps(res, indent=1, default=float))
