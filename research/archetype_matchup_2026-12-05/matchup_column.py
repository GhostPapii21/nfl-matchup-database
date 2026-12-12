"""Add archetype x defense matchup columns to a parlay-reads sheet (research/parlay_reads_2026-12-05/reads.py output).

    python3 research/archetype_matchup_2026-12-05/matchup_column.py --reads <dir with reads.csv> --week 13 [--injuries <parquet>] [--out <dir>]

Writes <out>/reads_matchup.csv (reads.csv + matchup columns; rush rows left blank) and <out>/MATCHUP_READS.md
(per-player plain-words read). Safe to run after every post-inactives re-run: it only reads reads.csv and nflverse files.
Uses 2026 games before --week only.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import features as F  # noqa: E402
from rules import matchup_call  # noqa: E402

ROOT = HERE.parents[1]
WX = {}
INJ_DEFAULT = sorted((ROOT / "data/historical/nflverse").glob("injuries_2026_pulled_*.parquet"))[-1]


def norm(s: str) -> str:
    s = str(s).lower().replace(".", "").replace("'", "").replace("-", " ")
    for suf in (" jr", " sr", " iii", " ii", " iv"):
        s = s.removesuffix(suf)
    return " ".join(s.split())


def name_map(week: int) -> dict:
    r = pd.read_parquet(F.ROSTER, columns=["gsis_id", "full_name", "team", "week"])
    r = r[r.week < week].sort_values("week")
    return {(norm(n), t): g for g, n, t, _ in r.itertuples(index=False)}


def outs_from_report(team: str, week: int, inj: pd.DataFrame) -> dict:
    st = F.regular_starters(team, week)
    rep = inj[(inj.team == team) & (inj.week == week) & inj.report_status.isin(["Out", "Doubtful"])]
    names = {norm(n): s for n, s in zip(rep.full_name, rep.report_status)}
    hit = st[st.player.map(norm).isin(names)]
    q = inj[(inj.team == team) & (inj.week == week) & (inj.report_status == "Questionable")]
    qn = set(map(norm, q.full_name))
    qhit = st[st.player.map(norm).isin(qn)]
    return {"db_out": int(hit.position.isin(F.DB).sum()), "lb_out": int(hit.position.isin(F.LB).sum()),
            "out_names": ", ".join(f"{r.player} ({r.position}, {names[norm(r.player)]})" for r in hit.itertuples()),
            "q_names": ", ".join(f"{r.player} ({r.position})" for r in qhit.itertuples())}


LANE_WORD = {"DEEP": "deep targets (15+ air yds) and explosive plays", "SHORT": "short targets and yards after catch",
             "ALPHA": "WR/TE yards per game and per target", "MID": "yards per target, short and intermediate"}


def final_call(call: str, action: str) -> str:
    if call == "UNDER_LEAN":
        return "UNDER (skip overs, every rung)"
    if call == "SKIP_OVER":
        return "SKIP OVER (under is a lean only)"
    if call == "OVER_LEAN":
        return "OVER main line or line-10 alt"
    if call == "OVER_OK":
        return "STEP UP alt" if action == "STEP_UP" else "OVER OK at main, never the under"
    if call == "AGREE":
        return {"STEP_UP": "STEP UP (engine)", "FADE": "SKIP OVER (engine fade)"}.get(action, "AGREE with FanDuel / pass")
    return "-"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--reads", required=True, help="directory holding reads.csv")
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--injuries", default=str(INJ_DEFAULT))
    ap.add_argument("--out")
    ap.add_argument("--analyst", help="dir with picks_live.csv + key_live.csv from the blind AI-analyst pass (optional)")
    ap.add_argument("--weather", help="pregame.weather forecasts json keyed by game_id (default weather_w<week>.json here)")
    a = ap.parse_args(argv)
    out = Path(a.out or a.reads)
    out.mkdir(parents=True, exist_ok=True)
    reads = pd.read_csv(Path(a.reads) / "reads.csv")
    rt, dt, cov = F.receiver_table(a.week), F.defense_table(a.week), F.coverage()
    inj = pd.read_parquet(a.injuries)
    wxf = Path(a.weather) if a.weather else HERE / f"sunday_w{a.week}" / f"weather_w{a.week}.json"
    if wxf.exists():
        WX.update(json.load(open(wxf)))
    nm = name_map(a.week)
    outs_cache = {}
    rows = []
    for _, row in reads.iterrows():
        r = row   # attribute access works on a Series; keeps column names like "line-20_rung" intact
        rec = {}
        if r.stat == "rec_yds":
            home, away = r.game.split("_")[1], r.game.split("_")[0]
            opp = home if r.team == away else away
            gid = nm.get((norm(r.player), r.team))
            p = rt.loc[gid] if gid in rt.index else None
            arch = p.archetype if p is not None else "NEW"
            d = dt.loc[opp] if opp in dt.index else None
            lane = F.lane_z(arch, d) if d is not None and arch in F.LANE else np.nan
            if opp not in outs_cache:
                outs_cache[opp] = outs_from_report(opp, a.week, inj)
            o = outs_cache[opp]
            avg = float(p.ypg) if p is not None else np.nan
            call, rule, why = matchup_call(arch, r.fanduel_line, avg, float(d.pass_yds_pg) if d is not None else np.nan, lane)
            dp = F.defense_by_pos(a.week)
            ps = str(p.pos).lower() if p is not None else ("te" if False else "wr")
            cf = F.coverage_fit(gid, opp) if gid else {}
            gc = F.game_context(f"{a.season}_{a.week:02d}_{r.game}", r.team)
            wx = WX.get(f"{a.season}_{a.week:02d}_{r.game}", {})
            k = wx.get("at_kickoff", {}); dg = wx.get("during_game", {})
            wtxt = ("indoors" if wx.get("status") == "INDOOR" else
                    f"{k.get('temp_f')}F, wind {k.get('wind_mph')} mph (max {dg.get('wind_mph_max')}), rain chance up to {dg.get('precip_chance_pct_max')}%"
                    if k else "")
            wk_inj = inj[(inj.week == a.week) & (inj.team == r.team)]
            own = wk_inj[wk_inj.full_name.map(norm) == norm(r.player)]
            qbs = wk_inj[(wk_inj.position == "QB") & wk_inj.report_status.notna()]
            rec = {"archetype": arch,
                   "own_injury": "; ".join(f"{x.report_status} ({x.report_primary_injury}), {x.practice_status}" for x in own.itertuples()
                                           if isinstance(x.report_status, str)),
                   "qb_injury": "; ".join(f"{x.full_name} {x.report_status} ({x.report_primary_injury}), {x.practice_status}" for x in qbs.itertuples()),
                   "tgt_pg": round(float(p.tgt_pg), 1) if p is not None else np.nan,
                   "rec_pg": round(float(p.rec_pg), 1) if p is not None else np.nan,
                   "tshare": round(float(p.tshare), 3) if p is not None else np.nan,
                   "gap_to_avg_pct": round((r.fanduel_line - avg) / avg * 100, 0) if p is not None else np.nan,
                   "gap_to_median_pct": round((r.fanduel_line - p.med_g) / max(p.med_g, 1) * 100, 0) if p is not None else np.nan,
                   "last3": F.last_n(gid, a.week) if gid else "",
                   "opp_pass_yds_rank": int(dt.pass_yds_pg.rank(ascending=False)[opp]) if d is not None else np.nan,
                   "opp_pos_yds_pg": round(float(dp.loc[opp, f"{ps}_yds_pg"]), 0) if opp in dp.index else np.nan,
                   "opp_pos_rec_pg": round(float(dp.loc[opp, f"{ps}_rec_pg"]), 1) if opp in dp.index else np.nan,
                   "opp_pos_yds_rank": int(dp.loc[opp, f"{ps}_yds_pg_rank"]) if opp in dp.index else np.nan,
                   "opp_rb_rec_pg": round(float(dp.loc[opp, "rb_rec_pg"]), 1) if opp in dp.index else np.nan,
                   "opp_pass_att_faced_pg": round(float(dp.loc[opp, "pass_att_pg"]), 1) if opp in dp.index else np.nan,
                   "opp_mofc_pct": cov.loc[opp, "mofc_pct"] if opp in cov.index else np.nan,
                   "man_minus_zone_ypt": round(cf.get("man_edge", np.nan), 2), "single_minus_two_high_ypt": round(cf.get("high1_edge", np.nan), 2),
                   "coverage_fit_ypt": round(cf.get("cov_fit", np.nan), 2),
                   "game_total": gc.get("total_line"), "team_fav": gc.get("team_fav"), "implied_team_total": gc.get("implied_tt"),
                   "weather": wtxt, "weather_flags": ",".join(wx.get("flags", [])),
                   "profile": (f"{p.tgt_pg:.1f} tgt/g, {p.tshare:.0%} share, aDOT {p.adot:.1f}, catch {p.catch_rate:.0%}, "
                               f"{p.ypt:.1f} yds/tgt, YAC {p.yac:.1f}, avg {p.ypg:.0f} / median {p.med_g:.0f}") if p is not None else "",
                   "season_avg": round(avg, 1) if p is not None else np.nan, "season_median": round(float(p.med_g), 1) if p is not None else np.nan,
                   "opp": opp, "opp_pass_yds_pg": round(float(d.pass_yds_pg), 0) if d is not None else np.nan,
                   "opp_wrte_yds_pg": round(float(d.wrte_yds_pg), 0) if d is not None else np.nan,
                   "opp_ypt": round(float(d.ypt), 2) if d is not None else np.nan,
                   "opp_ypt_deep": round(float(d.ypt_deep), 1) if d is not None else np.nan,
                   "opp_expl_rate": round(float(d.expl_rate), 3) if d is not None else np.nan,
                   "lane_softness_z": round(lane, 2) if lane == lane else np.nan,
                   "opp_man_pct": cov.loc[opp, "man_pct"] if opp in cov.index else np.nan,
                   "opp_mofo_pct": cov.loc[opp, "mofo_pct"] if opp in cov.index else np.nan,
                   "opp_db_lb_out": o["out_names"], "opp_db_lb_questionable": o["q_names"],
                   "matchup_call": call, "matchup_rule": rule, "final_call": final_call(call, r.action), "matchup_why": why}
        rows.append({**row.to_dict(), **rec})
    df = pd.DataFrame(rows)
    if a.analyst:
        df = add_analyst(df, Path(a.analyst))
    df.to_csv(out / "reads_matchup.csv", index=False)
    write_md(df[df.stat == "rec_yds"], out / "MATCHUP_READS.md", a.week)
    print(f"wrote {out/'reads_matchup.csv'} and MATCHUP_READS.md; calls: {df.matchup_call.value_counts().to_dict()}")


def add_analyst(df, d: Path) -> pd.DataFrame:
    picks = pd.read_csv(d / "picks_live.csv").merge(pd.read_csv(d / "key_live.csv"), left_on="id", right_on="rid")
    picks = picks.rename(columns={"action": "analyst_call", "reason": "analyst_reason", "confidence": "analyst_conf"})
    df = df.merge(picks[["game", "player", "team", "analyst_call", "analyst_conf", "analyst_reason"]], on=["game", "player", "team"], how="left")
    df.loc[df.stat != "rec_yds", ["analyst_call", "analyst_conf", "analyst_reason"]] = np.nan

    def cons(r):
        if r.stat != "rec_yds" or not isinstance(r.analyst_call, str):
            return ""
        rs = {"UNDER_LEAN": "under", "OVER_LEAN": "over", "OVER_OK": "over"}.get(r.matchup_call, "")
        an = {"UNDER": "under", "OVER": "over", "ALT_OVER": "over"}.get(r.analyst_call, "")
        if rs and an and rs == an:
            return f"BOTH {rs.upper()}"
        if rs and an and rs != an:
            return "CONFLICT: pass"
        if rs:
            return f"rules {rs}, analyst pass"
        if an:
            return f"analyst {an} only (weaker)"
        return "both pass"
    df["consensus"] = df.apply(cons, axis=1)
    return df


def write_md(df, path, week):
    L = [f"# Week {week} receiver reads: archetype x defense", "",
         "Each receiver gets an archetype from this season's games (before this week), the defense's numbers in the lane that archetype lives in,",
         "and a call from rules backtested on 2026 wk8-12 FanDuel lines (README.md in research/archetype_matchup_2026-12-05).",
         "Final call merges the matchup call with the engine action from the reads sheet. Secondary/LB outs are shown but did NOT move hit rates in the backtest.", ""]
    for a, txt in F.ARCHETYPES.items():
        L.append(f"- **{a}**: {txt}")
    L.append("")
    order = {"UNDER_LEAN": 0, "OVER_LEAN": 1, "OVER_OK": 2, "SKIP_OVER": 3, "AGREE": 4, "NO_PROFILE": 5}
    for g, gg in df.groupby("game"):
        L.append(f"## {g.replace('_', ' @ ')}")
        for r in gg.sort_values("matchup_call", key=lambda s: s.map(order)).itertuples():
            eng = f"engine {r.engine_median:g}" if r.engine_median == r.engine_median else "no engine row"
            line = f"- **{r.player}** ({r.team}, {r.archetype}) line {r.fanduel_line:g}, {eng}, season avg {r.season_avg if r.season_avg == r.season_avg else '-'}"
            line += f" / median {r.season_median if r.season_median == r.season_median else '-'}. **{r.final_call}.** {r.matchup_why}"
            if "analyst_call" in df and isinstance(r.analyst_call, str):
                line += f" _AI analyst: {r.analyst_call} ({r.analyst_reason}) -> {r.consensus}._"
            if isinstance(r.opp_db_lb_out, str) and r.opp_db_lb_out:
                line += f" {r.opp} starters out: {r.opp_db_lb_out}."
            L.append(line)
        L.append("")
    path.write_text("\n".join(L))


if __name__ == "__main__":
    main()
