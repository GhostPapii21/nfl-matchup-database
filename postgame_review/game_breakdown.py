"""How each game went, in football terms, written after every final game.

Rico (12-14): for every game, how did each breakout / ceiling player get there, what was the
weakness in the defense, was the offense firing on all cylinders, which quarterbacks could not
produce (and why: blitz, pressure, drives that died), was the QB a backup, who did each team
lean on in the fourth quarter and near the goal line, and who scored.

Sources: nflverse/ESPN play-by-play (data/historical/pbp_log), FTN charting (blitzers, pass
rushers, play action, screens, catchable, drops) when the week is posted, pregame roles from
engines.defense_role_memory. Every line is a count or yards from those files. Nothing is
inferred from video here: film is a separate step (engines.film_providers) and stays pending
until a real video model has watched the game. Research only.

    python -m postgame_review.game_breakdown --week 14            # every final game of the week
    python -m postgame_review.game_breakdown --games 2026_14_NO_CAR
"""
from __future__ import annotations

import argparse
import glob
import json
from pathlib import Path

import numpy as np
import pandas as pd

from engines import defense_role_memory as DRM
from engines import usage_reliance as UR

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research" / "game_reviews"
LESSONS = ROOT / "data" / "historical" / "postgame_lessons"
NV = ROOT / "data" / "historical" / "nflverse"
CEILING_YARDS = 80
BREAKOUT_OVER_NORM = 40
COLS = sorted(set(DRM.PBP_COLS + UR.COLS + [
    "passer_player_id", "passer_player_name", "qb_dropback", "pass_attempt", "sack", "qb_hit", "interception",
    "fumble_lost", "epa", "success", "first_down", "third_down_converted", "third_down_failed", "fixed_drive",
    "fixed_drive_result", "home_team", "away_team", "total_home_score", "total_away_score", "passing_yards",
    "qb_scramble", "yards_gained", "ydstogo"]))


def _ftn(season):
    files = sorted(glob.glob(str(NV / f"ftn_charting_{season}_pulled_*.parquet")))
    if not files:
        return None, None
    f = pd.read_parquet(files[-1], columns=["nflverse_game_id", "nflverse_play_id", "n_blitzers", "n_pass_rushers",
                                            "is_play_action", "is_screen_pass", "is_catchable_ball", "is_drop",
                                            "is_qb_out_of_pocket", "read_thrown", "n_defense_box", "week"])
    f = f.rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"})
    return f, Path(files[-1]).name


def _pct(a, b):
    return f"{a / b:.0%}" if b else "n/a"


def qb_lines(g, prior):
    """Per passer: production, blitz/pressure splits, drive sustain, starter vs backup."""
    out = []
    db = g[(g.qb_dropback == 1) & g.passer_player_id.notna()]
    for (team, pid), x in db.groupby(["posteam", "passer_player_id"]):
        if len(x) < 8:
            continue
        name = x.passer_player_name.dropna().iloc[0]
        att = int(x.pass_attempt.fillna(0).sum() - x.sack.fillna(0).sum())
        cmp_ = int(x.complete_pass.fillna(0).sum())
        yds = int(x.passing_yards.fillna(0).sum())
        epa = float(x.epa.mean())
        sacks, hits, ints = int(x.sack.fillna(0).sum()), int(x.qb_hit.fillna(0).sum()), int(x.interception.fillna(0).sum())
        prior_team = prior[(prior.posteam == team) & (prior.qb_dropback == 1)]
        starts = prior_team.groupby("game_id").passer_player_id.agg(lambda s: s.value_counts().index[0] if len(s.dropna()) else None)
        n_starts = int((starts == pid).sum())
        backup = n_starts < max(1, len(starts) // 2)
        line = {"team": team, "qb": name, "dropbacks": len(x), "cmp_att": f"{cmp_}/{att}", "pass_yards": yds,
                "epa_per_dropback": round(epa, 2), "sacks": sacks, "qb_hits": hits, "ints": ints,
                "prior_team_starts": n_starts, "prior_team_games": int(len(starts)), "backup_or_new": bool(backup),
                "third_down": f"{int(x[x.down == 3].first_down.fillna(0).sum())}/{int((x.down == 3).sum())}"}
        if "n_blitzers" in x and x.n_blitzers.notna().any():
            bl = x[x.n_blitzers.fillna(0) > 0]
            nb = x[(x.n_blitzers.fillna(0) == 0) & x.n_blitzers.notna()]
            pa = x[x.is_play_action == True]  # noqa: E712
            line["vs_blitz"] = {"dropbacks": len(bl), "epa": round(float(bl.epa.mean()), 2) if len(bl) else None,
                                "yards": int(bl.passing_yards.fillna(0).sum()), "sacks": int(bl.sack.fillna(0).sum()),
                                "first_downs": int(bl.first_down.fillna(0).sum())}
            line["no_blitz"] = {"dropbacks": len(nb), "epa": round(float(nb.epa.mean()), 2) if len(nb) else None,
                                "yards": int(nb.passing_yards.fillna(0).sum())}
            line["play_action"] = {"dropbacks": len(pa), "epa": round(float(pa.epa.mean()), 2) if len(pa) else None}
            thrown = x[x.is_catchable_ball.notna() & (x.pass_attempt == 1) & (x.sack.fillna(0) == 0)]
            line["catchable_rate"] = round(float(thrown.is_catchable_ball.astype(float).mean()), 2) if len(thrown) else None
            line["drops"] = int(x.is_drop.fillna(False).astype(bool).sum())
        else:
            line["vs_blitz"] = "FTN charting not posted for this game yet"
        drives = g[g.posteam == team].groupby("fixed_drive").agg(plays=("play_id", "size"), fd=("first_down", "sum"),
                                                                    result=("fixed_drive_result", "first"))
        line["drives"] = int(len(drives))
        line["sustained_drives"] = int((drives.fd >= 2).sum())
        line["three_and_out_or_less"] = int((drives.fd == 0).sum())
        line["shut_down"] = bool((epa < -0.15) or (att >= 20 and yds < 150))
        why = []
        if line["shut_down"]:
            if sacks + hits >= 6:
                why.append(f"under heat: {sacks} sacks + {hits} hits on {len(x)} dropbacks")
            vb = line.get("vs_blitz")
            if isinstance(vb, dict) and vb["dropbacks"] >= 5 and (vb["epa"] or 0) < -0.2:
                why.append(f"blitz beat him: {vb['dropbacks']} blitzed dropbacks, EPA {vb['epa']}")
            if line.get("catchable_rate") is not None and line["catchable_rate"] < 0.7:
                why.append(f"accuracy: {line['catchable_rate']:.0%} of throws catchable (FTN)")
            if line.get("drops", 0) >= 3:
                why.append(f"receivers dropped {line['drops']}")
            if ints:
                why.append(f"{ints} INT")
            if line["three_and_out_or_less"] >= line["drives"] / 2:
                why.append(f"drives died: {line['three_and_out_or_less']} of {line['drives']} drives without a first down")
            if backup:
                why.append(f"not the usual starter ({n_starts} of {len(starts)} prior team starts)")
            line["why_shut_down"] = why or ["no single cause in the counts; needs film"]
        out.append(line)
    return out


def standouts(g, lines_game, prior_pg, ftn_on):
    """Ceiling / breakout games and how the player got there."""
    pg = DRM.player_games(g)
    res = []
    for _, r in pg.iterrows():
        prior = prior_pg[prior_pg.player_id == r.player_id]
        n = prior.game_id.nunique()
        avg_comb = (prior.combined_yards.sum() / n) if n else None
        over = (r.combined_yards - avg_comb) if avg_comb is not None else None
        big = r.rec_yards >= CEILING_YARDS or r.rush_yards >= CEILING_YARDS or r.combined_yards >= 100 or r.tds >= 2
        breakout = over is not None and over >= BREAKOUT_OVER_NORM
        if not (big or breakout):
            continue
        role = lines_game[lines_game.player_id == r.player_id]
        p = g[(g.receiver_player_id == r.player_id) | (g.rusher_player_id == r.player_id)]
        yds = p.receiving_yards.fillna(0).where(p.receiver_player_id == r.player_id, 0) + p.rushing_yards.fillna(0).where(p.rusher_player_id == r.player_id, 0)
        longest = float(yds.max()) if len(yds) else 0.0
        opp_now = r.targets + r.carries
        opp_prior = ((prior.targets.sum() + prior.carries.sum()) / n) if n else None
        ypo_now = r.combined_yards / opp_now if opp_now else 0
        ypo_prior = ((prior.combined_yards.sum()) / max(prior.targets.sum() + prior.carries.sum(), 1)) if n else None
        how = []
        if opp_prior is not None:
            if opp_now >= opp_prior * 1.3 and opp_now - opp_prior >= 3:
                how.append(f"more opportunity: {int(opp_now)} targets+carries vs {opp_prior:.1f} usual")
            if ypo_prior and ypo_now >= ypo_prior * 1.4:
                how.append(f"efficiency: {ypo_now:.1f} yds per opportunity vs {ypo_prior:.1f} usual")
        else:
            how.append("no prior 2026 game to compare")
        if r.combined_yards > 0 and longest / r.combined_yards >= 0.4:
            how.append(f"one big play: longest {longest:.0f} = {longest / r.combined_yards:.0%} of his yards")
        q4 = p[p.qtr >= 4]
        if len(q4):
            how.append(f"Q4: {len(q4)} touches/targets for {int(yds[p.qtr >= 4].sum())} yds")
        rz = p[p.yardline_100 <= 20]
        if len(rz):
            how.append(f"red zone: {len(rz)} opportunities, {int(r.tds)} TD")
        tg = p[p.receiver_player_id == r.player_id]
        if len(tg):
            loc = tg.pass_location.value_counts().to_dict()
            deep = int((tg.air_yards >= 15).sum())
            how.append(f"targets by side {loc}, {deep} deep (15+ air yds), YAC {int(tg.yards_after_catch.fillna(0).sum())}")
            if ftn_on and "n_blitzers" in tg:
                bl = tg[tg.n_blitzers.fillna(0) > 0]
                pa = tg[tg.is_play_action == True]  # noqa: E712
                scr = tg[tg.is_screen_pass == True]  # noqa: E712
                how.append(f"vs blitz {len(bl)} targets {int(bl.receiving_yards.fillna(0).sum())} yds; play action {len(pa)}; screens {len(scr)}")
        res.append({"player": r["name"], "team": r.posteam, "vs": r.defteam,
                    "pregame_role": role.role.iloc[0] if len(role) else "outside top roles",
                    "targets": int(r.targets), "receptions": int(r.receptions), "rec_yards": int(r.rec_yards),
                    "carries": int(r.carries), "rush_yards": int(r.rush_yards), "tds": int(r.tds),
                    "own_avg_combined": None if avg_comb is None else round(avg_comb, 1),
                    "vs_norm": None if over is None else round(over, 1), "breakout": bool(breakout), "how": how})
    return sorted(res, key=lambda x: -(x["rec_yards"] + x["rush_yards"]))


def defense_weakness(lines_game):
    out = []
    for d, x in lines_game.groupby("defteam"):
        x = x[x.role.isin(DRM.ROLES)].copy()
        x["metric"] = np.where(x.role.str.startswith("RB"), x.combined_vs_norm, x.rec_vs_norm)
        worst = x.sort_values("metric", ascending=False).head(2)
        best = x.sort_values("metric").head(1)
        top = x[x.role.isin(["WR1", "WR2"])]
        rest = lines_game[(lines_game.defteam == d) & ~lines_game.role.isin(["WR1", "WR2"])]
        out.append({"defense": d,
                    "gave_most_vs_norm": [f"{r.role} {r['name']} {r.metric:+.0f}" for _, r in worst.iterrows() if pd.notna(r.metric)],
                    "held_best": [f"{r.role} {r['name']} {r.metric:+.0f}" for _, r in best.iterrows() if pd.notna(r.metric)],
                    "top2_wr_vs_norm": round(float((top.rec_yards - top.prior_rec_avg.fillna(0)).sum()), 1),
                    "everyone_else_vs_norm": round(float((rest.rec_yards - rest.prior_rec_avg.fillna(0)).sum()), 1)})
    return out


def team_summary(g):
    out = {}
    for t, x in g.groupby("posteam"):
        out[t] = {"plays": int(len(x)), "yards": int(x.yards_gained.fillna(0).sum()), "epa_per_play": round(float(x.epa.mean()), 2),
                  "success_rate": round(float(x.success.mean()), 2),
                  "third_down": f"{int(x.third_down_converted.fillna(0).sum())}/{int((x.third_down_converted.fillna(0) + x.third_down_failed.fillna(0)).sum())}",
                  "explosives": int(((x.play_type == 'pass') & (x.yards_gained >= 20)).sum() + ((x.play_type == 'run') & (x.yards_gained >= 15)).sum()),
                  "red_zone_trips": int(x[x.yardline_100 <= 20].fixed_drive.nunique()),
                  "first_half_epa": round(float(x[x.qtr <= 2].epa.mean()), 2), "second_half_epa": round(float(x[x.qtr >= 3].epa.mean()), 2)}
        out[t]["firing"] = bool(out[t]["epa_per_play"] >= 0.15 and out[t]["success_rate"] >= 0.48)
    return out


def breakdown(gid, pbp, lines, ftn):
    g = pbp[pbp.game_id == gid].copy()
    if not len(g):
        return None
    week = int(g.week.iloc[0])
    ftn_on = False
    if ftn is not None and (ftn.game_id == gid).any():
        g = g.merge(ftn[ftn.game_id == gid].drop(columns=["week"]), on=["game_id", "play_id"], how="left")
        ftn_on = True
    plays = g[g.play_type.isin(["pass", "run"]) & (g.two_point_attempt.fillna(0) == 0)]
    prior = pbp[pbp.week < week]
    prior_pg = DRM.player_games(prior[prior.play_type.isin(["pass", "run"]) & (prior.two_point_attempt.fillna(0) == 0)])
    lg = lines[lines.game_id == gid]
    up = UR.load(pbp=g)
    q4 = UR.fourth_quarter(up)
    q4_lean = {t: [f"{r['name']} {int(r.n)} {r.kind}s ({int(r.caught)} caught, {int(r.yards)} yds) when {r.state}"
                   for _, r in x.sort_values("n", ascending=False).head(5).iterrows()] for t, x in q4.groupby("posteam")}
    tds = UR.touchdowns(up)
    last = g.dropna(subset=["total_home_score"]).iloc[-1]
    return {"game_id": gid, "week": week, "home": last.home_team, "away": last.away_team,
            "final": f"{last.away_team} {int(last.total_away_score)} at {last.home_team} {int(last.total_home_score)}",
            "ftn_charting": ftn_on, "film": "pending (no video analysis in this breakdown)",
            "teams": team_summary(plays), "quarterbacks": qb_lines(plays, prior),
            "standouts": standouts(plays, lg, prior_pg, ftn_on), "defense": defense_weakness(lg),
            "fourth_quarter_lean": q4_lean,
            "touchdowns": [{"player": r["name"], "team": r.posteam, "tds": int(r.tds), "rush": int(r.rush_tds), "rec": int(r.rec_tds),
                            "from_inside5": int(r.from_inside5)} for _, r in tds.sort_values("tds", ascending=False).iterrows()]}


def to_markdown(b):
    L = [f"# {b['game_id']}: how the game went", "", f"Final: {b['final']}. FTN charting: {'yes' if b['ftn_charting'] else 'not posted yet'}. "
         f"Film: {b['film']}. Counts from play-by-play; research only.", "", "## Offenses"]
    for t, s in b["teams"].items():
        L.append(f"- **{t}** {'firing on all cylinders' if s['firing'] else 'not firing'}: {s['plays']} plays, {s['yards']} yds, EPA/play {s['epa_per_play']} "
                 f"(1st half {s['first_half_epa']}, 2nd half {s['second_half_epa']}), success {s['success_rate']:.0%}, 3rd down {s['third_down']}, "
                 f"{s['explosives']} explosives, {s['red_zone_trips']} red-zone trips")
    L += ["", "## Quarterbacks"]
    for q in b["quarterbacks"]:
        flag = " **SHUT DOWN**" if q["shut_down"] else ""
        L.append(f"- **{q['qb']} ({q['team']})**{flag}{' (backup/new starter)' if q['backup_or_new'] else ''}: {q['cmp_att']}, {q['pass_yards']} yds, "
                 f"EPA/db {q['epa_per_dropback']}, {q['sacks']} sacks, {q['qb_hits']} hits, {q['ints']} INT, 3rd down {q['third_down']}, "
                 f"{q['sustained_drives']}/{q['drives']} drives with 2+ first downs")
        vb = q.get("vs_blitz")
        if isinstance(vb, dict):
            L.append(f"  - vs blitz: {vb['dropbacks']} dropbacks, EPA {vb['epa']}, {vb['yards']} yds, {vb['sacks']} sacks, {vb['first_downs']} first downs; "
                     f"no blitz EPA {q['no_blitz']['epa']}; play action {q['play_action']['dropbacks']} (EPA {q['play_action']['epa']}); "
                     f"catchable {q.get('catchable_rate')}; drops {q.get('drops')}")
        elif vb:
            L.append(f"  - {vb}")
        if q.get("why_shut_down"):
            L.append(f"  - why: {'; '.join(q['why_shut_down'])}")
    L += ["", "## Ceiling and breakout games: how they got there"]
    for s in b["standouts"]:
        tag = "breakout" if s["breakout"] else "ceiling"
        L.append(f"- **{s['player']} ({s['team']} vs {s['vs']}, pregame {s['pregame_role']}, {tag})**: {s['receptions']}/{s['targets']} for {s['rec_yards']} rec, "
                 f"{s['carries']} carries {s['rush_yards']} rush, {s['tds']} TD; own avg {s['own_avg_combined']} ({s['vs_norm']:+} vs norm)" if s["vs_norm"] is not None else
                 f"- **{s['player']} ({s['team']} vs {s['vs']}, pregame {s['pregame_role']})**: {s['rec_yards']} rec, {s['rush_yards']} rush, {s['tds']} TD")
        for h in s["how"]:
            L.append(f"  - {h}")
    L += ["", "## Where each defense broke (vs the players' own averages)"]
    for d in b["defense"]:
        L.append(f"- **{d['defense']} D** gave most: {', '.join(d['gave_most_vs_norm'])}; held best: {', '.join(d['held_best'])}; "
                 f"top-2 WRs {d['top2_wr_vs_norm']:+}, everyone else {d['everyone_else_vs_norm']:+}")
    L += ["", "## Fourth quarter: who they leaned on (targets count even when incomplete)"]
    for t, xs in b["fourth_quarter_lean"].items():
        L.append(f"- **{t}**: " + "; ".join(xs))
    L += ["", "## Touchdowns"]
    L.append("; ".join(f"{t['player']} ({t['team']}) {t['tds']} ({t['rush']} rush, {t['rec']} rec, {t['from_inside5']} from inside 5)" for t in b["touchdowns"]) or "none")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--week", type=int)
    ap.add_argument("--games", nargs="*")
    a = ap.parse_args(argv)
    from postgame_review.pbp_log import load_season
    pbp = load_season(a.season, columns=COLS)
    week = a.week or int(pbp.week.max())
    doc, roles, lines = DRM.build(a.season, week, pbp=pbp)
    ftn, ftn_file = _ftn(a.season)
    games = a.games or sorted(pbp[pbp.week == week].game_id.unique())
    od = OUT / f"{a.season}_wk{week:02d}"
    od.mkdir(parents=True, exist_ok=True)
    allb = []
    for gid in games:
        b = breakdown(gid, pbp, lines, ftn)
        if b is None:
            print(f"{gid}: no plays logged"); continue
        (od / f"{gid}.breakdown.md").write_text(to_markdown(b))
        allb.append(b)
        shut = [q["qb"] for q in b["quarterbacks"] if q["shut_down"]]
        print(f"{gid}: {len(b['standouts'])} ceiling/breakout games, QB shut down: {shut or 'none'}")
    LESSONS.mkdir(parents=True, exist_ok=True)
    out = LESSONS / f"{a.season}_wk{week:02d}_breakdowns.json"
    old = json.loads(out.read_text()) if out.exists() else {"games": []}
    keep = [x for x in old.get("games", []) if x["game_id"] not in {b["game_id"] for b in allb}]
    out.write_text(json.dumps({"season": a.season, "week": week, "ftn_file": ftn_file, "games": keep + allb}, indent=1, default=str) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
