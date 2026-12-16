"""Build all P1 archetype outputs (BNRN-28). Research only. Not validated. Not betting advice.

    python3 research/p1_player_archetypes_20261216/run.py

Writes research/p1_player_archetypes_20261216/out/. No network, no Odds API, no paid sources, no shared-ledger writes.
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import warnings

import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import archetypes as A  # noqa: E402

OUT = os.path.join(HERE, "out")
ASOF_WEEKS = list(range(5, 16))       # week W profile uses 2026 weeks < W; W=15 is the current pregame version
LAST_PLAYED = 14
PROGRAM_3160 = os.environ.get("BREAKOUT_3160_DIR", "/workspace/nfl-database/research/breakout_3160_program")


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def jdump(obj, name):
    with open(os.path.join(OUT, name), "w") as f:
        json.dump(obj, f, indent=1, default=lambda x: x.item() if hasattr(x, "item") else str(x))


def main():
    os.makedirs(os.path.join(OUT, "teams"), exist_ok=True)
    S = A.load_sources()
    pg = A.player_games(S)

    # ---------------- historical profile versions
    profs = [A.profile_asof(pg, w, S["roster"], S["ngs"], S["injuries"], S["hist_routes"]) for w in ASOF_WEEKS]
    allp = pd.concat(profs, ignore_index=True)
    allp.to_csv(os.path.join(OUT, "profiles_by_week.csv.gz"), index=False, float_format="%.4f")
    cur = allp[allp.asof_week == 15].copy()
    cur.to_csv(os.path.join(OUT, "profiles_current_asof_wk15.csv"), index=False, float_format="%.4f")

    # ---------------- archetype stability across versions
    stab = {}
    for arch in A.ARCHETYPES:
        col = f"A_{arch}_status"
        r = []
        for w in ASOF_WEEKS[:-1]:
            a = set(allp[(allp.asof_week == w) & (allp[col] == "member")].player_id)
            b = set(allp[(allp.asof_week == w + 1) & (allp[col] == "member")].player_id)
            if a:
                r.append(len(a & b) / len(a))
        stab[arch] = round(float(np.mean(r)), 3) if r else None

    # ---------------- descriptive link to outcomes (in-sample, weeks 9-14)
    out_pg = pg[["player_id", "week", "breakout", "rec_yds", "ppr"]]
    link = allp[allp.asof_week.between(9, 14)].merge(out_pg, left_on=["player_id", "asof_week"],
                                                    right_on=["player_id", "week"], how="inner")
    link_rows = []
    for arch, (poss, *_r) in A.ARCHETYPES.items():
        for posn in poss:
            g = link[link.pos == posn]
            col = f"A_{arch}_status"
            m, n = g[g[col] == "member"], g[g[col].isin(["non_member", "partial"])]
            if len(m) == 0:
                continue
            link_rows.append({"archetype": arch, "pos": posn, "member_player_weeks": len(m),
                              "member_breakout_rate": round(m.breakout.mean(), 3),
                              "nonmember_player_weeks": len(n), "nonmember_breakout_rate": round(n.breakout.mean(), 3)
                              if len(n) else None, "label": "IN-SAMPLE descriptive, 2026 wk9-14; not validation"})
    link_df = pd.DataFrame(link_rows)
    link_df.to_csv(os.path.join(OUT, "archetype_outcome_link_wk9_14_in_sample.csv"), index=False)

    # ---------------- QB allocation, failure attribution, migration
    alloc, rk = A.qb_allocation(S, LAST_PLAYED)
    alloc.to_csv(os.path.join(OUT, "qb_target_allocation_thru_wk14.csv.gz"), index=False)
    rk.to_csv(os.path.join(OUT, "qb_change_receiver_rankings.csv"), index=False)
    fa = A.failure_attribution(S, LAST_PLAYED)
    fa.to_csv(os.path.join(OUT, "unsuccessful_target_attribution_thru_wk14.csv"), index=False)
    mig = A.migration_events(pg, S["snaps"], LAST_PLAYED)
    mig.to_csv(os.path.join(OUT, "opportunity_migration_events.csv.gz"), index=False)
    msum = A.migration_summary(mig)
    msum["placebo"] = A.migration_placebo(pg, mig, LAST_PLAYED)
    # secondary beneficiary (observed history): players whose share rose >= 5 pp in >= 1 event before week W
    sb = mig[mig.delta_share >= 0.05].groupby("player_id").agg(sb_events=("game_id", "nunique"),
                                                                sb_mean_gain=("delta_share", "mean"),
                                                                sb_last_week=("week", "max"))
    cur = cur.merge(sb, left_on="player_id", right_index=True, how="left")
    cur["secondary_beneficiary_history"] = cur.sb_events.fillna(0) > 0

    # ---------------- defense allowances (TE / RB matchup intelligence) as of wk15
    dall = A.defense_allowances(pg, 15)
    dall.to_csv(os.path.join(OUT, "defense_te_rb_allowances_asof_wk15.csv"), index=False, float_format="%.4f")
    g15 = S["games"][(S["games"].week == 15) & (S["games"].game_type == "REG")]
    opp15 = {**dict(zip(g15.home_team, g15.away_team)), **dict(zip(g15.away_team, g15.home_team))}
    te = cur[cur.pos == "TE"].copy()
    te["opp_wk15"] = te.team.map(opp15)
    lg = dall[["te_tgt_pg", "te_yds_pg", "te_ypt", "te_mid10_share", "te_rz_tgt_pg"]].mean()
    te = te.merge(dall[["defteam", "te_tgt_pg", "te_yds_pg", "te_ypt", "te_mid10_share", "te_rz_tgt_pg"]],
                  left_on="opp_wk15", right_on="defteam", how="left")
    for c in ("te_tgt_pg", "te_yds_pg", "te_ypt", "te_mid10_share", "te_rz_tgt_pg"):
        te[c + "_rel"] = (te[c] / lg[c]).round(3)
    te_cols = ["player", "team", "opp_wk15", "tgt_share", "A_primary_volume", "A_vertical_seam_dest",
               "A_possession_safety_valve", "A_yac", "A_red_zone", "A_blocking_first_proxy", "te_tgt_pg_rel",
               "te_yds_pg_rel", "te_ypt_rel", "te_mid10_share_rel", "te_rz_tgt_pg_rel", "thin_reason",
               "projection_ready", "production_weight"]
    te[te_cols].sort_values("tgt_share", ascending=False).to_csv(
        os.path.join(OUT, "te_matchup_context_wk15.csv"), index=False, float_format="%.3f")

    # ---------------- Defensive Injury Intelligence 2.0 (weeks 5-14; wk15 report not published yet)
    miss_all, ben_all = [], []
    for w in range(5, LAST_PLAYED + 1):
        prof_w = allp[allp.asof_week == w]
        m, b = A.def_injury_2(S, prof_w, w)
        miss_all.append(m)
        ben_all.append(b)
    miss = pd.concat(miss_all, ignore_index=True)
    ben = pd.concat(ben_all, ignore_index=True)
    miss.to_csv(os.path.join(OUT, "def_injury2_missing_defenders_wk5_14.csv"), index=False)
    ben = ben.merge(out_pg.rename(columns={"week": "w_"}), left_on=["player_id", "week"], right_on=["player_id", "w_"],
                    how="left").drop(columns=["w_"])
    ben.to_csv(os.path.join(OUT, "def_injury2_beneficiary_board_wk5_14.csv"), index=False)
    roles15 = A.defender_roles(S, 15)
    roles15.assign(responsibilities=roles15.responsibilities.apply(";".join)).to_csv(
        os.path.join(OUT, "defender_responsibilities_asof_wk15.csv"), index=False, float_format="%.4f")

    # descriptive: tagged vs near-miss beneficiaries, unique player-weeks
    bu = ben.sort_values("tagged_beneficiary", ascending=False).drop_duplicates(["player_id", "week"])
    di_desc = {}
    for lab, g in (("tagged", bu[bu.tagged_beneficiary]), ("listed_not_tagged", bu[~bu.tagged_beneficiary])):
        g = g.dropna(subset=["breakout"])
        di_desc[lab] = {"player_weeks": int(len(g)), "breakouts": int(g.breakout.sum()),
                        "rate": round(float(g.breakout.mean()), 3) if len(g) else None,
                        "by_pos": g.groupby("pos").breakout.agg(["size", "sum"]).to_dict("index")}
    base = link.groupby("pos").breakout.mean().round(3).to_dict()
    di_desc["baseline_breakout_rate_relevant_players_wk9_14"] = base
    di_desc["by_responsibility_tagged"] = (bu[bu.tagged_beneficiary].dropna(subset=["breakout"])
                                           .groupby("responsibility").breakout.agg(["size", "sum"]).to_dict("index"))
    di_desc["label"] = "IN-SAMPLE descriptive (2026 wk5-14). Not validation; responsibility map pre-registered, not fitted."

    # which injuries were behind the 31/60 def_injury_boost
    contrib = []
    sel_path = os.path.join(PROGRAM_3160, "selections_3160_all60.csv")
    if os.path.exists(sel_path):
        sel = pd.read_csv(sel_path)
        x = sel[(sel.dib_secondary > 0) | (sel.dib_front > 0) | (sel.dib_lb_checkdown > 0)]
        for _, r in x.iterrows():
            names = [s.strip() for s in str(r.rep_def_out_names).split(";") if s.strip()]
            mm = miss[(miss.week == r.week) & (miss.defteam == r.opp)]
            resp = []
            for nm in names:
                nm0 = nm.rsplit(" (", 1)[0]
                rr = mm[mm.defender == nm0].responsibility.tolist()
                resp.append(f"{nm} -> {'/'.join(rr) if rr else 'not a 2.0 regular or not matched'}")
            bb = ben[(ben.week == r.week) & (ben.player == r["name"])]
            contrib.append({"week": int(r.week), "player": r["name"], "pos": r.pos, "team": r.team, "opp": r.opp,
                            "rank_3160": r["rank"], "dib_secondary": r.dib_secondary, "dib_front": r.dib_front,
                            "dib_lb_checkdown": r.dib_lb_checkdown, "defenders_out": "; ".join(resp),
                            "breakout": int(r.breakout), "ppr": r.ppr,
                            "v2_tagged": bool(bb.tagged_beneficiary.any()) if len(bb) else False,
                            "v2_listed": bool(len(bb)),
                            "v2_archetypes": "; ".join(sorted(set(bb[bb.tagged_beneficiary].archetype))) if len(bb) else ""})
    contrib_df = pd.DataFrame(contrib)
    contrib_df.to_csv(os.path.join(OUT, "def_injury_3160_contributors_in_sample.csv"), index=False)

    # ---------------- TE under-selection (descriptive)
    te_desc = te_underselection(pg, allp, PROGRAM_3160)
    jdump(te_desc, "te_underselection_descriptive.json")

    # ---------------- coverage report
    cov = coverage(cur, allp, miss, alloc, mig, fa)
    cov["archetype_week_to_week_member_retention"] = stab
    cov["migration_summary"] = msum
    cov["def_injury2_descriptive"] = di_desc
    cov["def_injury_3160_contributors"] = {
        "rows": int(len(contrib_df)),
        "hits": int(contrib_df.breakout.sum()) if len(contrib_df) else 0,
        "v2_tagged": int(contrib_df.v2_tagged.sum()) if len(contrib_df) else 0,
        "v2_tagged_hits": int(contrib_df[contrib_df.v2_tagged].breakout.sum()) if len(contrib_df) else 0,
        "source": sel_path if os.path.exists(sel_path) else "missing (program folder not on this box)"}
    cov["sources"] = {k: {"file": os.path.join("data/historical/nflverse", v),
                          "sha256": sha(os.path.join(A.NV, v))} for k, v in A.SOURCES.items()}
    cov["sources"]["hist_routes"] = {"file": "analysis/receiver_breakdown/history_route_coverage_2023_25.csv",
                                     "sha256": sha(A.HIST_ROUTES)}
    cov.update(A.FLAGS)
    jdump(cov, "coverage_report.json")
    write_team_md(cur, alloc, S)
    print(json.dumps({k: cov[k] for k in ("teams_with_profiles", "players_current", "players_by_pos_current",
                                          "profile_rows_all_versions")}, default=str))
    print("migration", json.dumps(msum, default=str)[:600])
    print("di", json.dumps(di_desc, default=str)[:900])
    print("stab", stab)


def te_underselection(pg, allp, prog):
    d = {"label": "Descriptive only. 2026 wk9-14 is the tuning set (in-sample)."}
    rel = allp.merge(pg[["player_id", "week", "breakout", "rec_yds", "tgt"]].rename(columns={"tgt": "tgt_game"}),
                     left_on=["player_id", "asof_week"], right_on=["player_id", "week"])
    w = rel[rel.asof_week.between(9, 14)]
    d["breakouts_wk9_14_by_pos_relevant_players"] = w.groupby("pos").breakout.agg(["size", "sum", "mean"]).round(3).to_dict("index")
    hi = w[w.tgt_share >= 0.20]
    d["breakout_rate_given_prior_tgt_share_ge_20pct"] = hi.groupby("pos").breakout.agg(["size", "sum", "mean"]).round(3).to_dict("index")
    d["rec_yds_p90_given_prior_tgt_share_ge_20pct"] = hi.groupby("pos").rec_yds.quantile(0.9).round(1).to_dict()
    d["games_over_110_rec_yds_wk1_14"] = pg[pg.rec_yds > 110].groupby("pos").size().to_dict()
    d["games_ppr_over_22_wk1_14"] = pg[pg.ppr > 22].groupby("pos").size().to_dict()
    d["te_with_prior_tgt_share_ge_20pct_per_week_wk9_14"] = round(float(
        w[(w.pos == "TE") & (w.tgt_share >= 0.20)].groupby("asof_week").size().mean()), 2)
    teb = w[(w.pos == "TE") & (w.breakout == 1)]
    d["te_breakouts_wk9_14"] = [{"week": int(r.asof_week), "player": r.player, "team": r.team,
                                 "prior_tgt_share": round(float(r.tgt_share), 3), "rec_yds": float(r.rec_yds),
                                 "A_primary_volume": r.A_primary_volume, "A_vertical_seam_dest": r.A_vertical_seam_dest,
                                 "A_red_zone": r.A_red_zone} for _, r in teb.iterrows()]
    sp = os.path.join(prog, "selections_3160_all60.csv")
    up = os.path.join(prog, "unselected_breakouts_64.csv")
    if os.path.exists(sp) and os.path.exists(up):
        s = pd.read_csv(sp)
        u = pd.read_csv(up).drop_duplicates(["week", "name"])
        pr = {}
        for posn in ("WR", "RB", "TE"):
            sel = s[s.pos == posn]
            tp = int(sel.breakout.sum())
            fn = int((u.pos == posn).sum())
            pr[posn] = {"selected": int(len(sel)), "hits": tp,
                        "precision": round(tp / len(sel), 3) if len(sel) else None,
                        "unselected_breakouts": fn, "recall": round(tp / (tp + fn), 3) if (tp + fn) else None}
        d["candidate_3160_precision_recall_by_pos_in_sample"] = pr
        d["candidate_3160_te_breakout_ranks"] = u[u.pos == "TE"][[c for c in u.columns if c in (
            "week", "name", "team", "rank", "cand_rank", "rank_market_edge", "ppr")]].to_dict("records")
    d["mechanisms_observed"] = [
        "Same breakout bar for TE and WR (110 rec yds or 22 PPR) while TE target volume is lower, so TE base rate is lower "
        "and a logistic model with is_te learns a negative TE intercept.",
        "Few TEs carry a 20%+ prior target share in any week, so few TEs reach the top-10 probability band.",
        "4 of the 6 TE breakouts in wk9-14 had a pregame vertical_seam_dest score >= 0.73 (see te_breakouts_wk9_14); "
        "small n, in-sample.",
        "Low false positives at TE are an artifact of zero TE selections; TE recall is the relevant measure."]
    return d


def coverage(cur, allp, miss, alloc, mig, fa):
    teams = sorted(cur.team.dropna().unique())
    stat_cols = [c for c in cur.columns if c.startswith("A_") and c.endswith("_status")]
    members = {c[2:-7]: cur[c].value_counts().to_dict() for c in stat_cols}
    missing = {}
    for c in ["ngs_avg_separation", "own_report_status", "hist_2023_25_route_tree", "tgt_consistency", "yaco_per_att",
              "ybc_per_att", "box_avg", "sy_conv", "contested_catch", "yacoe_per_rec", "snap_pct"]:
        if c in cur:
            missing[c] = round(float(cur[c].isna().mean()), 3)
    reasons = {
        "ngs_avg_separation": "NGS weekly lists only qualifying receivers; pull ends wk13.",
        "own_report_status": "Week 15 injury report not yet published at build time (all null for as-of wk15); "
                             "players not on a report are also null.",
        "hist_2023_25_route_tree": "Only veterans charted in 2023-25 history file; rookies/new players missing.",
        "tgt_consistency": "Needs 3+ games.", "yaco_per_att": "PFR advanced rushing missing for some backs/games.",
        "ybc_per_att": "Same as yaco_per_att.", "box_avg": "FTN box count missing on some plays.",
        "sy_conv": "No short-yardage carries.", "contested_catch": "No contested targets.",
        "yacoe_per_rec": "No receptions with nflverse xYAC.", "snap_pct": "Snap row not mapped to gsis id (PFR id map gap).",
    }
    thin = cur[cur.thin_reason != ""]
    return {
        "teams_with_profiles": len(teams), "teams": teams,
        "players_current": int(len(cur)), "players_by_pos_current": cur.pos.value_counts().to_dict(),
        "teams_by_pos_current": {p: int(cur[cur.pos == p].team.nunique()) for p in ("WR", "TE", "RB")},
        "thin_data_players_current": int(len(thin)), "thin_by_pos": thin.pos.value_counts().to_dict(),
        "profile_rows_all_versions": int(len(allp)), "asof_weeks": ASOF_WEEKS,
        "unique_players_all_versions": int(allp.player_id.nunique()),
        "archetype_status_counts_current": members,
        "not_classifiable": {k: v[1] for k, v in A.NOT_CLASSIFIABLE.items()},
        "field_missing_rate_current": missing, "field_missing_reasons": reasons,
        "qb_allocation_rows": int(len(alloc)), "qbs_profiled": int(alloc.qb_id.nunique()) if len(alloc) else 0,
        "migration_rows": int(len(mig)), "failure_attribution_receivers": int(len(fa)),
        "def_injury2_missing_defender_rows_wk5_14": int(len(miss)),
        "def_injury2_responsibility_counts": miss.responsibility.value_counts().to_dict() if len(miss) else {},
        "gaps": [
            "No 2026 pre-snap alignment (slot/outside/inline/backfield): slot separator, boundary possession, versatile, "
            "inline and move TE archetypes are not classified.",
            "No 2026 route-level data (routes run, route participation, route concepts, targeted route by concept): "
            "route participation uses snap share as a labelled proxy; route trees exist only for 2023-25 (history file).",
            "No 2026 per-play coverage (man/zone, shell): QB allocation vs man/zone and coverage-specific route "
            "performance are not computed for 2026.",
            "No blocking-concept charting: zone runner not classified; line-vs-front uses FTN box counts, PFR yards "
            "before contact and run outcomes only. No individual OL grades.",
            "No pressure charting in pbp 2026: pressure is a proxy (QB hit or FTN out-of-pocket).",
            "No offensive/defensive personnel groupings for 2026; defensive scheme adjustments after injuries are unknown.",
            "No CB shadow / coverage-attention data: those migration triggers are not testable.",
            "Coordinator changes are not in any structured repo source.",
            "ESPN depth chart snapshots stop at 2026-10-09: defensive responsibility labels after that date use the "
            "last snapshot plus weekly roster position and snap/PFR usage (flagged in resp_source).",
            "Week 15 injury report not published at build time: Defensive Injury 2.0 runs for weeks 5-14 only.",
        ],
    }


def write_team_md(cur, alloc, S):
    stat_cols = [c for c in cur.columns if c.startswith("A_") and c.endswith("_status")]
    for team, g in cur.groupby("team"):
        L = [f"# {team}: player archetype profiles as of 2026 Week 15 pregame (weeks 1-14 only)", "",
             "Research only. Not validated. Not betting advice. projection_ready=false, production_weight=0.", ""]
        for posn in ("WR", "TE", "RB"):
            gg = g[g.pos == posn].sort_values("opps", ascending=False)
            if gg.empty:
                L += [f"## {posn}", "", "No relevant player with 10+ opportunities or 25%+ snaps.", ""]
                continue
            L += [f"## {posn}", "", "| Player | G | Tgt sh | Car sh | Members (score) | Partial | Path | Notes |",
                  "|---|---|---|---|---|---|---|---|"]
            for _, r in gg.iterrows():
                mem = [f"{c[2:-7]} {r[c[:-7]]:.2f}" for c in stat_cols if r[c] == "member"]
                par = [c[2:-7] for c in stat_cols if r[c] == "partial"]
                sit = [c[2:] for c in g.columns if c.startswith("S_") and bool(r[c])]
                notes = []
                if r.thin_reason:
                    notes.append("THIN: " + r.thin_reason)
                if isinstance(r.get("hist_2023_25_route_tree"), str):
                    notes.append("2023-25 routes: " + r.hist_2023_25_route_tree)
                if bool(r.get("secondary_beneficiary_history")):
                    notes.append(f"secondary beneficiary in {int(r.sb_events)} absence game(s)")
                rc = r.role_change_tgt_share
                if np.isfinite(rc) and abs(rc) >= 0.05:
                    notes.append(f"L4 target share {rc:+.2f} vs season")
                L.append(f"| {r.player} | {int(r.games)} | {r.tgt_share:.2f} | {r.carry_share:.2f} | "
                         f"{', '.join(mem + sit) or '-'} | {', '.join(par) or '-'} | {r.breakout_path} | {'; '.join(notes)} |")
            L.append("")
        a = alloc[(alloc.team == team) & (alloc.situation == "all")]
        if len(a):
            L += ["## QB target allocation (weeks 1-14, throw-aways excluded)", ""]
            for qb, q in a.groupby("qb"):
                top = q.sort_values("share_with_qb", ascending=False).head(5)
                L.append(f"- {qb} ({int(q.qb_targets_in_situation.iat[0])} targets): " + ", ".join(
                    f"{r.receiver} {r.share_with_qb:.0%}" for _, r in top.iterrows()))
            L.append("")
        L += ["Not classifiable for 2026 (no source): " + ", ".join(A.NOT_CLASSIFIABLE), ""]
        with open(os.path.join(OUT, "teams", f"{team}.md"), "w") as f:
            f.write("\n".join(L))


if __name__ == "__main__":
    main()
