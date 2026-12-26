"""Opportunity: targets, target share, carries and snaps, lately against the season, plus the work left by players who are out.

`plays()` is the season's play-by-play before this week, read once and shared with the pressure and randomness parts.
"""
from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

import pandas as pd

from engines.intelligence.history import COLS
from ghost6.intake import GSIS_TO_NFLVERSE
from one_model.contract import result, utc, who

EXTRA = ["play_id", "fixed_drive", "series", "series_success"]
SKILL = ("QB", "RB", "FB", "HB", "WR", "TE")
WORTH = {"target_share": .04, "carry_share": .10, "snaps": .10}       # a change smaller than this is noise, not news
NAME = {"target_share": "target share", "carry_share": "share of carries", "snaps": "snap share"}


@lru_cache(maxsize=2)
def pins(root):
    return json.loads((Path(root) / "engines/current_inputs.json").read_text())["inputs"]


@lru_cache(maxsize=8)
def _read(root, key, cols=None):
    return pd.read_parquet(Path(root) / pins(root)[key]["path"], columns=list(cols) if cols else None)


def _source(ctx, key):
    """The pinned file. Its rows are cut to earlier weeks, so for a finished game it stands in for the file of that day."""
    p = pins(ctx.root)[key]
    s = {"path": p["path"], "through_week": p.get("latest_week"), "rows_used": f"before week {ctx.week}"}
    if p.get("pulled_utc") and utc(p["pulled_utc"]) <= ctx.as_of:
        s["made_at"] = p["pulled_utc"]
    return s


def plays(ctx):
    """Runs and passes in this season's games from earlier weeks only."""
    if f"pbp_{ctx.season}" not in pins(ctx.root):
        raise FileNotFoundError(f"no pinned play-by-play for {ctx.season}")
    d = _read(ctx.root, f"pbp_{ctx.season}", tuple(COLS + EXTRA))
    return d[(d.season == ctx.season) & (d.week < ctx.week) & (d.season_type == "REG") & d.posteam.notna() & ((d.pass_attempt == 1) | (d.rush_attempt == 1)) & (d.two_point_attempt != 1)]


def roster(ctx):
    """gsis id -> team, name, position from the newest weekly roster no later than this week."""
    r = _read(ctx.root, "roster_2026", ("team", "week", "season", "full_name", "gsis_id", "pfr_id", "position"))
    r = r[(r.season == ctx.season) & (r.week <= ctx.week) & r.gsis_id.notna()].sort_values("week").drop_duplicates("gsis_id", keep="last")
    return r.assign(team=r.team.replace(GSIS_TO_NFLVERSE))


def usage(ctx):
    """One row per player and game he touched or was thrown the ball in, with his share of his team's work."""
    d = plays(ctx)
    t = d[(d.pass_attempt == 1) & (d.sack != 1) & d.receiver_player_id.notna()]
    c = d[(d.rush_attempt == 1) & (d.qb_kneel != 1) & d.rusher_player_id.notna()]
    k = ["game_id", "week", "posteam"]
    red = t.yardline_100 <= 20
    a = t.assign(red=red).groupby([*k, "receiver_player_id"]).agg(targets=("pass_attempt", "size"), catches=("complete_pass", "sum"), rec_yds=("receiving_yards", "sum"), air=("air_yards", "sum"), red_targets=("red", "sum")).rename_axis([*k, "id"])
    b = c.groupby([*k, "rusher_player_id"]).agg(carries=("rush_attempt", "size"), rush_yds=("rushing_yards", "sum")).rename_axis([*k, "id"])
    u = a.join(b, how="outer").fillna(0).reset_index().rename(columns={"posteam": "team"})
    s = u.groupby(["game_id", "team"])[["targets", "carries"]].transform("sum")
    return u.assign(target_share=u.targets / s.targets, carry_share=u.carries / s.carries)


def snaps(ctx):
    s = _read(ctx.root, "snaps_2026", ("game_id", "season", "week", "game_type", "pfr_player_id", "team", "offense_snaps", "offense_pct"))
    s = s[(s.season == ctx.season) & (s.week < ctx.week) & (s.game_type == "REG") & (s.offense_snaps > 0)]
    r = roster(ctx).dropna(subset=["pfr_id"]).drop_duplicates("pfr_id").set_index("pfr_id").gsis_id
    return s.assign(id=s.pfr_player_id.map(r)).dropna(subset=["id"])[["game_id", "week", "id", "offense_pct"]].rename(columns={"offense_pct": "snaps"})


def _pct(v):
    return f"{100 * v:.0f}%"


def build(ctx):
    try:
        u, s, r = usage(ctx), snaps(ctx), roster(ctx)
    except (FileNotFoundError, KeyError) as e:
        return result("opportunity", "MISSING", missing=[str(e)])
    lineup = (ctx.prior.get("lineup") or {}).get("data") or {}
    out = {p["id"]: p for p in lineup.get("out", [])}
    r = r[r.team.isin([ctx.away, ctx.home]) & r.position.isin(SKILL)]
    g = s.merge(u.drop(columns=["team"]), on=["game_id", "week", "id"], how="outer").fillna({c: 0 for c in ("targets", "catches", "rec_yds", "air", "red_targets", "carries", "rush_yds", "target_share", "carry_share")})
    g = g.sort_values("week")
    players, table, summary, missing, teams = {}, {}, [], [], {}
    last = plays(ctx).groupby("posteam").week.agg(["max", "nunique"])
    for t in (ctx.away, ctx.home):
        rows, games = [], sorted(u[u.team == t].week.unique())
        teams[t] = []
        if t not in last.index:
            missing.append(f"{t}: no games stored before week {ctx.week}")
            continue
        for p in r[r.team == t].itertuples():
            z = g[g.id == p.gsis_id]
            if z.empty:
                continue
            m = {"id": p.gsis_id, "name": p.full_name, "pos": p.position, "out": p.gsis_id in out, "games": len(z), "last_week": int(z.week.max())}
            for n, q in (("season", z), ("last3", z.tail(3)), ("last7", z.tail(7))):
                m[n] = {c: round(float(q[c].mean()), 3) for c in ("targets", "target_share", "catches", "rec_yds", "carries", "carry_share", "rush_yds", "red_targets", "snaps") if q[c].notna().any()}
            rows.append(m)
        table[t] = sorted(rows, key=lambda m: -(m["last7"]["targets"] + m["last7"]["carries"]))
        # Work that is newly free: what players who are out now had of the team's last three games. Added up over the
        # same games, so two backs who took turns are not counted twice. A quarterback's runs are not up for grabs.
        z = u[(u.team == t) & u.week.isin(games[-3:])]
        for m in rows:
            m["left"] = {k: round(float(z[z.id == m["id"]][k].sum() / max(z[k].sum(), 1)), 3) if m["out"] and m["pos"] != "QB" else 0.0 for k in ("targets", "carries")}
        gone = [m for m in rows if m["left"]["targets"] >= .05 or m["left"]["carries"] >= .10]
        free = {k: sum(m["left"][k] for m in gone) for k in ("targets", "carries")}
        if gone:
            what = " and ".join(f"{_pct(v)} of the {k}" for k, v in free.items() if v >= .05)
            teams[t].append({"says": "note", "kind": "vacated", "strength": round(min(1, max(free.values()) / .3), 2), "text": f"{', '.join(m['name'] for m in gone)} out: {what} from the last 3 games is up for grabs"})
            summary.append(f"{t}: {', '.join(m['name'] for m in gone)} played lately and are out. They had {what} in the last 3 games." if len(gone) > 1 else f"{t}: {gone[0]['name']} played lately and is out. He had {what} in the last 3 games.")
        for m in table[t]:
            if m["out"] or m["pos"] == "QB":
                continue
            ev, a, b = [], m["season"], m["last3"]
            n = m["games"]
            if n >= 5 and m["last_week"] >= games[-1] - 2:
                for c, mk in (("target_share", ["targets", "receptions", "rec_yds"]), ("carry_share", ["carries", "rush_yds"]), ("snaps", None)):
                    if c not in a or c not in b or (c == "carry_share" and m["pos"] not in ("RB", "FB", "HB")):
                        continue
                    v = b[c] - a[c]
                    if abs(v) >= WORTH[c]:
                        ev.append({"says": "up" if v > 0 else "down", "kind": c, "strength": round(min(1, abs(v) / (3 * WORTH[c])), 2), "text": f"His {NAME[c]} is {_pct(b[c])} over his last 3 games against {_pct(a[c])} over all {n}", **({"markets": mk} if mk else {})})
            same = [x for x in gone if x["pos"] == m["pos"] or {x["pos"], m["pos"]} <= {"WR", "TE"}]
            if same and (m["last7"]["target_share"] >= .08 or m["last7"]["carry_share"] >= .10):
                k = "carries" if m["pos"] in ("RB", "FB", "HB") else "targets"
                v = sum(x["left"][k] for x in same)
                if v >= .05:
                    ev.append({"says": "up", "kind": "vacated", "strength": round(min(1, v / .3), 2), "text": f"{', '.join(x['name'] for x in same)} had {_pct(v)} of the {k} in the last 3 games and {'is' if len(same) == 1 else 'are'} out"})
            if ev:
                players[who(t, m["name"])] = ev
        top = [m for m in table[t] if not m["out"]]
        rec = sorted(top, key=lambda m: -m["last7"]["target_share"])[:3]
        rb = max((m for m in top if m["pos"] in ("RB", "FB", "HB")), key=lambda m: m["last7"]["carry_share"], default=None)
        summary.append(f"{t} targets over each player's last 7 games: {', '.join(f'{m['name']} {_pct(m['last7']['target_share'])} ({m['last7']['targets']:.1f} a game)' for m in rec)}." + (f" {rb['name']} gets {_pct(rb['last7']['carry_share'])} of the carries ({rb['last7']['carries']:.1f} a game)." if rb else ""))
        if last.loc[t, "max"] < ctx.week - 2:
            missing.append(f"{t}: plays stop at week {int(last.loc[t, 'max'])}")
    missing_ok = ["routes run are not in any free 2026 source, so snap share stands in for them"]
    return result("opportunity", "PARTIAL" if missing else "OK", summary, players, teams, {"players": table}, [_source(ctx, k) for k in (f"pbp_{ctx.season}", "snaps_2026", "roster_2026")], missing + missing_ok)
