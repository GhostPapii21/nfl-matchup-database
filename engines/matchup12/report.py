"""Pre-game scouting report for every game of a week (Phase 1 output), scored by the loop's current champion.

    python -m engines.matchup12.report --season 2026 --week 15 \
        --weather runs/blueprint_slate_2026_wk15/weather.json --out runs/matchup12/pregame_2026_wk15
    # QB change known before kickoff:  --qb NYJ=00-00xxxxx

Writes SLATE.md (top ceiling calls + every game), one <game_id>.md per game, players.csv and report.json.
Everything comes from weeks before `week`. Sharp coverage / personnel columns (ctx_*) are season snapshots shown as
context only: they were never validated walk-forward, so the model does not use them.
"""
from __future__ import annotations

import argparse
import json
import os

import numpy as np
import pandas as pd

from . import data, features as F, grid, model as M, usage
from .loop import Loop, RUNS


def weather_from_nws(path: str | None) -> dict:
    if not path or not os.path.exists(path):
        return {}
    d = json.load(open(path))
    out = {}
    for gid, v in d.get("games", {}).items():
        fc = v.get("forecast") or {}
        if fc.get("status") == "INDOOR":
            out[gid] = {"wind": None, "freeze": False, "text": "indoors"}
            continue
        if fc.get("status") != "OK":
            out[gid] = {"wind": None, "freeze": False, "text": "no forecast"}
            continue
        k, dg = fc.get("at_kickoff", {}), fc.get("during_game", {})
        wind = dg.get("wind_mph_max", k.get("wind_mph"))
        summ = str(k.get("summary", "")).lower()
        chance = max(k.get("precip_chance_pct") or 0, dg.get("precip_chance_pct_max") or 0)
        freeze = ("FREEZING" in (fc.get("flags") or []) or (dg.get("temp_f_min") or 99) <= 34) and chance >= 30 \
            and any(w in summ for w in ("snow", "sleet", "freezing", "rain", "shower"))
        out[gid] = {"wind": wind, "freeze": bool(freeze),
                    "text": f"{k.get('temp_f')}F, wind up to {wind} mph, {chance}% precip, {k.get('summary')}"}
    return out


def _f(x, nd=2, pct=False):
    if x is None or (isinstance(x, float) and not np.isfinite(x)):
        return "-"
    return f"{100 * x:.0f}%" if pct else f"{x:.{nd}f}"


def grid_table(g: pd.DataFrame) -> list[str]:
    """4 depth rows x 3 lanes: 'YPA / comp% / 20+% / EPA (n)', weak zones in bold."""
    L = ["| depth | Left | Middle | Right |", "|---|---|---|---|"]
    for d in range(4):
        cells = []
        for l in range(3):
            r = g[g.zone == d * 3 + l].iloc[0]
            c = (f"{r.ypa_s:.1f} ypa, {100 * r.comp_s:.0f}% comp, {100 * r.expl_s:.0f}% 20+, "
                 f"{r.epa_s:+.2f} EPA ({int(r.n)}) x{r.weakness:.2f}")
            cells.append(f"**{c}**" if r.weak_flag else c)
        L.append(f"| {grid.DEPTHS[d]} | " + " | ".join(cells) + " |")
    return L


def spray_table(sp: dict) -> list[str]:
    L = ["| depth | Left | Middle | Right |", "|---|---|---|---|"]
    for d in range(4):
        cells = [f"{100 * sp['share'][d * 3 + l]:.0f}% (x{sp['rel'][d * 3 + l]:.2f} lg), {sp['epa_per'][d * 3 + l]:+.2f} EPA"
                 for l in range(3)]
        L.append(f"| {grid.DEPTHS[d]} | " + " | ".join(cells) + " |")
    return L


def role_lines(pl, off, dfn, names) -> list[str]:
    if pl.empty:
        return []
    r = pl.iloc[0]
    out_ids = set()
    for x in pl.teammates_out_ids.fillna(""):
        out_ids |= {i for i in str(x).split(";") if i}
    tm = ", ".join(names.get(i, i) for i in sorted(out_ids)) or "none flagged"
    L = [f"**Role changes ({off})**: teammates out: {tm}; target share vacated {_f(pl.vac_tgt.max(), pct=True)}, "
         f"carry share vacated {_f(pl.vac_car_same.max(), pct=True)}.",
         f"QB: {r.qb_name or '?'} (EPA/dropback {r.qb_epa_rel:+.3f} vs league{', NEW STARTER in last 3 games' if r.qb_change else ''}). "
         f"Opposing QB: {r.opp_qb_name or '?'} ({r.opp_qb_epa_rel:+.3f} vs league; blitzed vs not, relative to the league gap {r.opp_qb_blitz_gap:+.3f}, "
         f"negative = he collapses vs the blitz; {off} blitz rate x{r.own_blitz_rel:.2f} league). {dfn} offense 3-and-out rate {100 * (r.opp_three_out_rel or 0):+.0f} pts vs league.",
         f"{dfn} defensive starters out: {r.def_out_names or 'none flagged'} (DL {r.def_out_DL}, LB {r.def_out_LB}, DB {r.def_out_DB}).",
         "Tested walk-forward 2025 + 2026: a teammate out at his position is the one role signal usage under-rates "
         "(about 1.5x the breakouts usage expects). Defensive injuries, QB change, weak or blitz-weak opposing QB: no proven effect.", ""]
    return L


def build(season, week, weather_path=None, qb_override=None, out=None, state=None, out_override=None):
    lp = Loop(season, state)
    champ, base = lp.load("champion.json"), lp.load("baseline.json")
    if champ is None:
        raise SystemExit("no champion yet: run python -m engines.matchup12.loop walkforward first")
    wx = weather_from_nws(weather_path)
    df = F.build_week(season, week, lp.p, live=True, weather=wx, qb_override=qb_override, out_override=out_override)
    if lp.p.get("volume_efficiency", True):
        from . import volume_efficiency as V
        df = V.live(df, season, week)
    names = data.roster(season).drop_duplicates("gsis_id", keep="last").set_index("gsis_id").full_name.to_dict()
    inj = F.context.injuries(season)
    inj_wk = inj[inj.week == week]
    df = df.join(M.predict(champ, df)).join(M.predict(base, df).add_prefix("base_"))
    df["rank_ceiling"] = df.p_breakout.rank(ascending=False, method="first").astype(int)
    allowed = usage.defense_allowed(season, week)
    from . import sharp_snapshot
    snap = sharp_snapshot.asof()
    dg = grid.defense_grid(season, week)
    out = out or os.path.join(RUNS, f"pregame_{season}_wk{week:02d}")
    os.makedirs(out, exist_ok=True)
    df.sort_values("p_breakout", ascending=False).to_csv(os.path.join(out, "players.csv"), index=False)
    # freeze the live card for Tuesday's grading (re-running after inactives before kickoff replaces it)
    frozen = df[["week", "game_id", "team", "opp", "player_id", "name", "pos", "p_breakout", "q90_ppr", "mean_ppr"]].copy()
    for c in ("p_breakout", "q90_ppr", "mean_ppr"):
        frozen[f"base_{c}"] = df[f"base_{c}"]
    frozen["champion"] = champ["version"]
    frozen.to_csv(os.path.join(lp.dir, "weeks", f"pregame_w{week:02d}.csv"), index=False)

    from .compatibility import packet
    with open(os.path.join(out, "compatibility.json"), "w") as handle:
        json.dump(packet(season, week, qb_override), handle, allow_nan=False)
    games = data.schedule_week(season, week)
    slate = [f"# Week {week} pre-game matchup engine ({season})", "",
             f"Champion {champ['version']} ({champ['tag']}). Static baseline {base['version']}. "
             "P(breakout) = WR/TE: 110+ rec yds or 22+ PPR; RB: 130+ scrimmage yds and a TD, or 22+ PPR.",
             "Data through week " + str(week - 1) + ". Live rows = players who played in their team's last game; "
             "re-run after inactives.",
             (f"Injury report for week {week}: {len(inj_wk)} entries loaded." if len(inj_wk) else
              f"Injury report for week {week} is not out yet: teammate-out and defense-out columns are empty until "
              "it is (python -m engines.matchup12.refresh_ngs pulls it), or pass --out TEAM=Player."), "",
             "Backtest (loop, drift-capped): 2026 wk9-14 top 10 hit 29/60 (usage-only 22/60); 2025 wk9-18 31/100 (32/100)."
             " Most of the gain comes from the opportunity model (betting-line team total + expected volume).", "",
             "## Top 20 ceiling calls", "",
             "| # | player | pos | team | opp | P(breakout) | q90 PPR | exp opps | PPR/opp | team total | mismatch | top zone | tgt share l7 | snap l3 | why |",
             "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for _, r in df.sort_values("p_breakout", ascending=False).head(20).iterrows():
        slate.append(f"| {r.rank_ceiling} | {r['name']} | {r.pos} | {r.team} | {r.opp} | {_f(r.p_breakout, pct=True)} | "
                     f"{_f(r.q90_ppr, 1)} | {_f(r.get('exp_opps'), 1)} | {_f(r.get('exp_eff'))} | {_f(r.get('implied_tt'), 1)} | {_f(r.mismatch)} | {r.top_zone} | {_f(r.tgt_share_l7, pct=True)} | "
                     f"{_f(r.snap_pct_l3, pct=True)} | {why(r)} |")
    slate += ["", "## Games", ""]
    rep = {"season": season, "week": week, "champion": champ["version"], "games": {}}
    for _, g in games.iterrows():
        gid = g.game_id
        w = wx.get(gid, {})
        lines = [f"# {g.away_team} @ {g.home_team} (week {week}, {g.gameday} {g.gametime} ET)", "",
                 f"Weather: {w.get('text', 'not loaded')}." + (" Deep-zone dampener ON." if (w.get('wind') or 0) >= 15 or w.get('freeze') else ""), ""]
        for off, dfn in ((g.away_team, g.home_team), (g.home_team, g.away_team)):
            qb = (qb_override or {}).get(off) or grid.expected_qb(season, off, week)
            sp = grid.qb_spray(season, off, week, n_games=lp.p["window"], qb_id=qb)
            a = allowed.loc[dfn] if dfn in allowed.index else None
            lines += [f"## {off} offense vs {dfn} defense", ""]
            if a is not None:
                lines += [f"**{dfn} defense, per game allowed (rank 1 = fewest, 32 = most)**: pass {a.pass_yds_pg:.0f} yds "
                          f"(#{int(a.pass_yds_rank)}), rush {a.rush_yds_pg:.0f} (#{int(a.rush_yds_rank)}), receiving {a.rec_yds_pg:.0f} (#{int(a.rec_yds_rank)}).", "",
                          "| to | targets | rec | rec yds | TD | PPR |", "|---|---|---|---|---|---|"]
                for pos in data.SKILL:
                    lines.append(f"| {pos} | {a[f'{pos}_tgt_pg']:.1f} (#{int(a[f'{pos}_tgt_rank'])}) | {a[f'{pos}_rec_pg']:.1f} (#{int(a[f'{pos}_rec_rank'])}) | "
                                 f"{a[f'{pos}_yds_pg']:.1f} (#{int(a[f'{pos}_yds_rank'])}) | {a[f'{pos}_td_pg']:.2f} (#{int(a[f'{pos}_td_rank'])}) | "
                                 f"{a[f'{pos}_ppr_pg']:.1f} (#{int(a[f'{pos}_ppr_rank'])}) |")
            if snap and dfn in snap.get("nfl-coverage-schemes", pd.DataFrame()).index:
                c, cp = snap["nfl-coverage-schemes"].loc[dfn], snap["nfl-coverage-stats-by-position"].loc[dfn]
                t, dl = snap["nfl-defensive-tendencies"].loc[dfn], snap["nfl-defensive-line-stats"].loc[dfn]
                lines += ["", f"**{dfn} coverage (Sharp, season to date, pulled {snap['_pulled_utc'][:10]})***: man {c.man_rate:.0f}%, zone {c.zone_rate:.0f}%, "
                          f"single-high {c.middle_closed_rate:.0f}%, two-high {c.middle_open_rate:.0f}%. Yards per target allowed: WR {cp.ypt_allowed_wr}, "
                          f"TE {cp.ypt_allowed_te}, RB {cp.ypt_allowed_rb}, outside {cp.ypt_allowed_outside}, slot {cp.ypt_allowed_slot}. "
                          f"Blitz {t.blitz_rate:.0f}%, light box {t.light_box_rate:.0f}%, heavy box {t.heavy_box_rate:.0f}%, pressure {dl.pressure_rate:.0f}%."]
            lines += ["", f"**{dfn} 12-zone vulnerability box** (weeks 1-{week - 1}, shrunk to league; x = weakness vs league, bold = weak spot x1.15+ on 12+ targets):", ""]
            lines += grid_table(dg[dg.defteam == dfn])
            lines += ["", f"**{off} QB spray, last {len(sp['weeks'])} games** ({'starter only' if sp['source'] == 'qb' else 'whole team: QB change or small sample'}, {sp['n']} targets):", ""]
            lines += spray_table(sp)
            pl = df[(df.game_id == gid) & (df.team == off)].sort_values("p_breakout", ascending=False)
            lines += [""] + role_lines(pl, off, dfn, names)
            lines += ["", "| player | pos | P(brk) | base P | q90 | mismatch | qb fit | def fit | top zone | tgt% l7/szn | air% | catch / CROE | 20+% | chkdn% | RZ / EZ tgt% | carry% | snap l3 | inherit tgt / car | blitz x quick | box x RB | shell x deep* | slot/outside fit* | YPT to pos* | 11 x light* |",
                      "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
            for _, r in pl.iterrows():
                lines.append(
                    f"| {r['name']} | {r.pos} | {_f(r.p_breakout, pct=True)} | {_f(r.base_p_breakout, pct=True)} | {_f(r.q90_ppr, 1)} | "
                    f"{_f(r.mismatch)} | {_f(r.qb_fit)} | {_f(r.def_fit)} | {r.top_zone} | {_f(r.tgt_share_l7, pct=True)} / {_f(r.get('tgt_share_szn'), pct=True)} | "
                    f"{_f(r.air_share_l7, pct=True)} | {_f(r.catch_rate_l7, pct=True)} / {_f(r.croe_l7, pct=True)} | {_f(r.expl_rate_l7, pct=True)} | "
                    f"{_f(r.checkdown_rate_l7, pct=True)} | {_f(r.rz_tgt_share_l7, pct=True)} / {_f(r.ez_tgt_share_l7, pct=True)} | "
                    f"{_f(r.carry_share_l7, pct=True)} | {_f(r.snap_pct_l3, pct=True)} | {_f(r.inherit_tgt, pct=True)} / {_f(r.inherit_car, pct=True)} | {_f(r.blitz_quick)} | {_f(r.box_rush)} | "
                    f"{_f(r.get('ctx_shell_x_deep'))} | {_f(r.get('ctx_slot_outside_fit'))} | {_f(r.get('ctx_opp_ypt_pos_rel'))} | {_f(r.get('ctx_11_x_lightbox'))} |")
            lines += ["", f"QB time to throw (NGS, last 7): {_f(pl.qb_ttt.iloc[0] if len(pl) else np.nan)} s. "
                      f"{dfn} blitz rate {_f(pl.opp_blitz_rate.iloc[0] if len(pl) else np.nan, pct=True)}, light box (<=6) rate "
                      f"{_f(pl.opp_light_box_rate.iloc[0] if len(pl) else np.nan, pct=True)} (FTN, weeks 1-{week - 1}).", ""]
        lines += ["*context only (Sharp season snapshot, not validated walk-forward, not in the model). slot/outside fit = "
                  "unavailable without measured pre-snap alignment. The middle "
                  "lane describes target destination.", "",
                  "Not in the data: routes run, route participation / YPRR, pre-snap alignment (wide/slot/inline/backfield), "
                  "2026 per-play coverage and time to throw. Player 'route profile' = where his targets landed."]
        with open(os.path.join(out, f"{gid}.md"), "w") as f:
            f.write("\n".join(lines) + "\n")
        top = df[df.game_id == gid].sort_values("p_breakout", ascending=False).head(3)
        slate.append(f"- [{g.away_team} @ {g.home_team}]({gid}.md): " + ", ".join(
            f"{r['name']} {_f(r.p_breakout, pct=True)}" for _, r in top.iterrows()) + (f" - {w.get('text')}" if w else ""))
        rep["games"][gid] = {"weather": w, "top": top[["name", "pos", "team", "p_breakout", "q90_ppr", "mismatch"]].to_dict("records")}
    with open(os.path.join(out, "SLATE.md"), "w") as f:
        f.write("\n".join(slate) + "\n")
    json.dump(rep, open(os.path.join(out, "report.json"), "w"), indent=1, default=float)
    return df, out


def why(r) -> str:
    bits = []
    if (r.tgt_share_l7 or 0) >= 0.24:
        bits.append(f"{100 * r.tgt_share_l7:.0f}% targets")
    if (r.carry_share_l7 or 0) >= 0.5:
        bits.append(f"{100 * r.carry_share_l7:.0f}% carries")
    if r.def_fit >= 1.1:
        bits.append(f"opp weak where he catches (x{r.def_fit:.2f})")
    if r.opp_pos_ppr_rel >= 1.15:
        bits.append(f"opp #{int(r.opp_pos_ppr_rank)} PPR to {r.pos}")
    if (r.ez_tgt_share_l7 or 0) >= 0.3:
        bits.append("end-zone role")
    if r.freeze or (r.wind or 0) >= 15:
        bits.append("weather dampener")
    return "; ".join(bits) or "volume"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--week", type=int, required=True)
    ap.add_argument("--weather")
    ap.add_argument("--qb", action="append", default=[], help="TEAM=gsis_id when the starter changes")
    ap.add_argument("--ruled-out", action="append", default=[], help="TEAM=Player Name (or gsis id) ruled out")
    ap.add_argument("--out")
    ap.add_argument("--state")
    ap.add_argument("--opportunity-explosive-out", help="optional NEW research CSV; no production adjustment")
    ap.add_argument("--shared-target-budget-input", help="JSON array of pregame team target budget manifests; research only")
    a = ap.parse_args(argv)
    if a.shared_target_budget_input and not a.opportunity_explosive_out:
        ap.error("--shared-target-budget-input requires --opportunity-explosive-out")
    qb = dict(x.split("=", 1) for x in a.qb)
    ro = {}
    for x in a.ruled_out:
        t, n = x.split("=", 1)
        ro.setdefault(t, set()).add(n)
    df, out = build(a.season, a.week, a.weather, qb, a.out, a.state, ro)
    if a.opportunity_explosive_out:
        from .opportunity_explosive import export_native
        manifests = None
        if a.shared_target_budget_input:
            with open(a.shared_target_budget_input, encoding="utf-8") as f:
                manifests = json.load(f)
        export_native(df, a.season, a.opportunity_explosive_out, budget_manifests=manifests)
    print(out)
    print(df.sort_values("p_breakout", ascending=False).head(15)[["name", "pos", "team", "opp", "p_breakout", "q90_ppr",
                                                                   "mismatch", "top_zone"]].to_string(index=False))


if __name__ == "__main__":
    main()

