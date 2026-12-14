"""Who each offense relies on: fourth quarter by score state, red zone, goal line, touchdowns.

Rico (12-14): "who does each team rely on in the fourth quarter to try to make plays? Even if
they miss the ball, that counts" and "who has been the reliable person in the end zone".

Every number here is a count of OPPORTUNITIES from the play-by-play (targets count even when
incomplete, carries count even for no gain) plus what came of them (catches, yards, TDs).
Score state is the offense's margin at the snap: trailing 9+, trailing 1-8, tied, leading 1-8,
leading 9+. Kneel-downs, spikes and two-point tries are excluded. Recall only.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research" / "usage_reliance"
COLS = ["game_id", "week", "posteam", "defteam", "qtr", "play_type", "score_differential", "yardline_100",
        "receiver_player_id", "receiver_player_name", "rusher_player_id", "rusher_player_name",
        "complete_pass", "receiving_yards", "rushing_yards", "touchdown", "td_player_id", "td_player_name",
        "two_point_attempt", "down", "play_id", "pass_touchdown", "rush_touchdown"]
STATES = (("trail_9plus", -99, -9), ("trail_1_8", -8, -1), ("tied", 0, 0), ("lead_1_8", 1, 8), ("lead_9plus", 9, 99))


def _state(diff):
    for name, lo, hi in STATES:
        if lo <= diff <= hi:
            return name
    return "unknown"


def load(season=2026, pbp=None):
    if pbp is None:
        from postgame_review.pbp_log import load_season
        pbp = load_season(season, columns=COLS)
    p = pbp[pbp.play_type.isin(["pass", "run"]) & (pbp.two_point_attempt.fillna(0) == 0)].copy()
    p["state"] = p.score_differential.fillna(0).astype(int).map(_state)
    return p


def _touches(p):
    t = p[p.receiver_player_id.notna()].assign(player_id=p.receiver_player_id, name=p.receiver_player_name, kind="target",
                                               caught=p.complete_pass.fillna(0), yards=p.receiving_yards.fillna(0))
    c = p[p.rusher_player_id.notna() & (p.play_type == "run")].assign(player_id=p.rusher_player_id, name=p.rusher_player_name,
                                                                      kind="carry", caught=0, yards=p.rushing_yards.fillna(0))
    x = pd.concat([t, c], ignore_index=True)
    x["scored"] = (x.td_player_id == x.player_id).astype(int)
    return x


def fourth_quarter(p):
    """Per team-game-player Q4 opportunities by score state (targets include incompletions)."""
    q4 = _touches(p[p.qtr >= 4])
    g = q4.groupby(["game_id", "week", "posteam", "defteam", "player_id", "name", "state", "kind"]).agg(
        n=("play_id", "size"), caught=("caught", "sum"), yards=("yards", "sum"), tds=("scored", "sum")).reset_index()
    return g


def red_zone(p):
    x = _touches(p[p.yardline_100 <= 20])
    x["goal_line"] = (x.yardline_100 <= 5).astype(int)
    return x.groupby(["game_id", "week", "posteam", "defteam", "player_id", "name", "kind"]).agg(
        rz=("play_id", "size"), inside5=("goal_line", "sum"), tds=("scored", "sum")).reset_index()


def touchdowns(p):
    td = p[(p.touchdown == 1) & p.td_player_id.notna() & (p.td_player_id.isin(p.receiver_player_id) | p.td_player_id.isin(p.rusher_player_id))]
    td = td[(td.td_player_id == td.receiver_player_id) | (td.td_player_id == td.rusher_player_id)]
    per = td.groupby(["game_id", "week", "posteam", "defteam", "td_player_id", "td_player_name"]).agg(
        tds=("play_id", "size"),
        rush_tds=("rush_touchdown", "sum"), rec_tds=("pass_touchdown", "sum"),
        from_inside5=("yardline_100", lambda s: int((s <= 5).sum())),
        longest=("yardline_100", "max")).reset_index().rename(columns={"td_player_id": "player_id", "td_player_name": "name"})
    return per


def team_profile(p, team, as_of_week, last_n=None):
    """Who a team leans on, from its games up to and including as_of_week (use as_of_week = next week - 1)."""
    x = p[(p.posteam == team) & (p.week <= as_of_week)]
    weeks = sorted(x.week.unique())
    if last_n:
        x = x[x.week.isin(weeks[-last_n:])]
    games = int(x.game_id.nunique())
    q4 = fourth_quarter(x)
    q4_tot = q4.groupby(["player_id", "name", "kind"]).agg(n=("n", "sum"), caught=("caught", "sum"), yards=("yards", "sum"), tds=("tds", "sum")).reset_index()
    team_q4 = {k: int(q4[q4.kind == k].n.sum()) for k in ("target", "carry")}
    q4_tot["share"] = q4_tot.apply(lambda r: round(r.n / max(team_q4[r.kind], 1), 3), axis=1)
    by_state = {}
    for state, _lo, _hi in STATES:
        s = q4[(q4.state == state)].groupby(["name", "kind"]).n.sum().sort_values(ascending=False)
        if len(s):
            tot = {k: int(q4[(q4.state == state) & (q4.kind == k)].n.sum()) for k in ("target", "carry")}
            by_state[state] = [{"player": n, "kind": k, "n": int(v), "share": round(v / max(tot[k], 1), 2)}
                               for (n, k), v in s.head(4).items()]
    rz = red_zone(x).groupby(["player_id", "name", "kind"]).agg(rz=("rz", "sum"), inside5=("inside5", "sum"), tds=("tds", "sum")).reset_index()
    td = touchdowns(x)
    tdp = td.groupby(["player_id", "name"]).agg(tds=("tds", "sum"), games_with_td=("game_id", "nunique"),
                                                multi_td_games=("tds", lambda s: int((s >= 2).sum())),
                                                from_inside5=("from_inside5", "sum")).reset_index().sort_values("tds", ascending=False)
    top = lambda df, kind, col, n=5: [  # noqa: E731
        {"player": r["name"], col: int(r[col]), **({"share": r["share"], "caught": int(r.caught), "yards": int(r.yards)} if "share" in df else {"inside5": int(r.inside5), "tds": int(r.tds)})}
        for _, r in df[df.kind == kind].sort_values(col, ascending=False).head(n).iterrows()]
    return {
        "team": team, "as_of_week": int(as_of_week), "games": games, "window": f"last {last_n}" if last_n else "season",
        "q4_targets": top(q4_tot, "target", "n"), "q4_carries": top(q4_tot, "carry", "n"),
        "q4_by_score_state": by_state,
        "red_zone_targets": top(rz, "target", "rz"), "red_zone_carries": top(rz, "carry", "rz"),
        "touchdowns": [{"player": r["name"], "tds": int(r.tds), "games_with_td": int(r.games_with_td), "td_rate_per_game": round(r.games_with_td / max(games, 1), 2),
                        "multi_td_games": int(r.multi_td_games), "from_inside5": int(r.from_inside5)} for _, r in tdp.head(6).iterrows()],
    }


def multi_td_games(p, week=None):
    td = touchdowns(p if week is None else p[p.week == week])
    m = td[td.tds >= 2].sort_values(["week", "tds"], ascending=[True, False])
    return [{"week": int(r.week), "game_id": r.game_id, "team": r.posteam, "opponent": r.defteam, "player": r["name"],
             "tds": int(r.tds), "rush_tds": int(r.rush_tds), "rec_tds": int(r.rec_tds), "from_inside5": int(r.from_inside5)} for _, r in m.iterrows()]


def defense_allowed(p, defense, as_of_week, last_n=5):
    """What a defense gives up late and near the goal line: Q4 targets/yards and red-zone TDs by opponent role kind."""
    x = p[(p.defteam == defense) & (p.week <= as_of_week)]
    weeks = sorted(x.week.unique())[-last_n:]
    x = x[x.week.isin(weeks)]
    td = touchdowns(x)
    return {"defense": defense, "weeks": [int(w) for w in weeks],
            "tds_allowed": int(td.tds.sum()), "rush_tds": int(td.rush_tds.sum()), "rec_tds": int(td.rec_tds.sum()),
            "multi_td_players": [f"wk{int(r.week)} {r.posteam} {r['name']} {int(r.tds)}" for _, r in td[td.tds >= 2].iterrows()],
            "q4_yards_allowed_per_game": round(float(_touches(x[x.qtr >= 4]).yards.sum()) / max(len(weeks), 1), 1)}


def build(season=2026, as_of_week=None, pbp=None):
    p = load(season, pbp)
    wk = int(as_of_week or p.week.max())
    p = p[p.week <= wk]
    teams = sorted(set(p.posteam.dropna()))
    return {
        "season": season, "as_of_week": wk, "method": __doc__.split("\n\n")[1].strip(),
        "teams": {t: {"season": team_profile(p, t, wk), "last5": team_profile(p, t, wk, 5)} for t in teams},
        "defenses": {t: defense_allowed(p, t, wk) for t in teams},
        "multi_td_games_this_week": multi_td_games(p, wk),
        "multi_td_games_season": multi_td_games(p),
    }


def team_markdown(team, prof):
    s, l5 = prof["season"], prof["last5"]
    out = [f"# {team}: who they rely on (through week {s['as_of_week']}, {s['games']} games)", ""]
    fmt = lambda xs: "; ".join(f"{x['player']} {x.get('n', x.get('rz'))}" + (f" ({x['share']:.0%}, {x['caught']} caught, {x['yards']} yds)" if "share" in x else f" ({x['inside5']} inside 5, {x['tds']} TD)") for x in xs)  # noqa: E731
    out += [f"**Q4 targets (incl. incompletions), season:** {fmt(s['q4_targets'])}",
            f"**Q4 targets, last 5:** {fmt(l5['q4_targets'])}",
            f"**Q4 carries, season:** {fmt(s['q4_carries'])}", "", "**Q4 by score state (season):**"]
    for state, rows in s["q4_by_score_state"].items():
        out.append(f"- {state}: " + "; ".join(f"{r['player']} {r['n']} {r['kind']}s ({r['share']:.0%})" for r in rows))
    out += ["", f"**Red-zone targets:** {fmt(s['red_zone_targets'])}", f"**Red-zone carries:** {fmt(s['red_zone_carries'])}", "",
            "**Touchdowns:** " + "; ".join(f"{t['player']} {t['tds']} TD in {t['games_with_td']} games ({t['td_rate_per_game']:.0%} of games), {t['multi_td_games']} multi-TD, {t['from_inside5']} from inside 5" for t in s["touchdowns"])]
    return "\n".join(out) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--season", type=int, default=2026)
    ap.add_argument("--as-of-week", type=int)
    ap.add_argument("--out", default=str(OUT))
    a = ap.parse_args(argv)
    doc = build(a.season, a.as_of_week)
    out = Path(a.out)
    (out / f"md_wk{doc['as_of_week']:02d}").mkdir(parents=True, exist_ok=True)
    (out / f"reliance_{a.season}_wk{doc['as_of_week']:02d}.json").write_text(json.dumps(doc, indent=1, default=str) + "\n")
    prev = json.loads((out / "latest.json").read_text()).get("as_of_week", 0) if (out / "latest.json").exists() else 0
    if doc["as_of_week"] >= prev:  # a re-run of an older week never moves "latest" backwards
        (out / "latest.json").write_text(json.dumps({"file": f"reliance_{a.season}_wk{doc['as_of_week']:02d}.json", "as_of_week": doc["as_of_week"]}) + "\n")
    for t, prof in doc["teams"].items():
        (out / f"md_wk{doc['as_of_week']:02d}" / f"{t}.md").write_text(team_markdown(t, prof))
    print(f"usage reliance as of week {doc['as_of_week']}: {len(doc['teams'])} teams; multi-TD games this week:")
    for m in doc["multi_td_games_this_week"]:
        print(f"  {m['team']} {m['player']} {m['tds']} TD ({m['rush_tds']} rush, {m['rec_tds']} rec) vs {m['opponent']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
