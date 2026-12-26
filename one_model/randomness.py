"""Game randomness: the range of scripts a line like this has really produced, who needs which script, and how wide each forecast is."""
from __future__ import annotations

import numpy as np
import pandas as pd

from one_model.conditions import line
from one_model.contract import result, who
from one_model.lineup import frozen, packet
from one_model.opportunity import _source, plays, roster

SINCE, NEAR = 2006, 1.0
STATE = {"ahead": "leading by 8 or more", "close": "within 7", "behind": "trailing by 8 or more"}
MAIN = {"QB": "pass_yds", "RB": "rush_yds", "WR": "rec_yds", "TE": "rec_yds"}


def alike(ctx, m, near=NEAR):
    """Finished games with a closing spread and total close to this one, from earlier days only. Widened until there are 150."""
    g = pd.read_csv(ctx.root / "data/historical/nflverse/games.csv", usecols=["game_id", "season", "gameday", "result", "total", "spread_line", "total_line"], low_memory=False)
    g = g[(g.season >= SINCE) & (g.gameday < ctx.kickoff_utc.date().isoformat()) & g.result.notna() & g.spread_line.notna() & g.total_line.notna()]
    g = g.assign(won_by=np.where(g.spread_line >= 0, g.result, -g.result), by=g.spread_line.abs(), over=g.total - g.total_line)
    for w in (near, 1.5, 2, 3, 5):
        z = g[((g.by - m["by"]).abs() <= w) & ((g.total_line - m["total"]).abs() <= 3 * w)]
        if len(z) >= 150:
            break
    return z, w


def scripts(ctx, m):
    z, w = alike(ctx, m)
    v = z.won_by
    r = {"games": len(z), "since": SINCE, "within_points": w, "favorite_wins": (v > 0).mean(), "favorite_by_14": (v >= 14).mean(), "one_score": (v.abs() <= 8).mean(), "underdog_wins": (v < 0).mean(), "underdog_by_8": (v <= -8).mean()}
    r = {k: round(float(x), 3) for k, x in r.items()} | {"games": len(z), "since": SINCE}
    total = m["total"] + z.over
    r["margin"] = {k: round(float(v.quantile(q)), 1) for k, q in (("low", .1), ("middle", .5), ("high", .9))}
    r["total"] = {k: round(float(total.quantile(q)), 1) for k, q in (("low", .1), ("middle", .5), ("high", .9))}
    return r


def leaning(ctx, d):
    """{player id: his chances per team play when ahead, close and behind}. A chance is a target or a carry."""
    d = d[d.score_differential.notna() & (d.qb_kneel != 1)]
    d = d.assign(state=np.select([d.score_differential >= 8, d.score_differential <= -8], ["ahead", "behind"], "close"))
    team = d.groupby(["game_id", "posteam", "state"]).size().rename("team_plays").reset_index()
    t = d[(d.pass_attempt == 1) & (d.sack != 1)].rename(columns={"receiver_player_id": "id"})
    c = d[(d.rush_attempt == 1) & (d.qb_scramble != 1)].rename(columns={"rusher_player_id": "id"})
    a = pd.concat([t[["game_id", "posteam", "state", "id"]], c[["game_id", "posteam", "state", "id"]]]).dropna(subset=["id"])
    seen = a[["game_id", "posteam", "id"]].drop_duplicates().merge(team, on=["game_id", "posteam"])        # only games he had a chance in
    n = a.groupby(["id", "state"]).size().rename("n")
    x = seen.groupby(["id", "state"]).team_plays.sum().to_frame().join(n).fillna({"n": 0})
    return x.assign(rate=x.n / x.team_plays).reset_index()


def build(ctx):
    missing, summary, players, sources, data = [], [], {}, [], {}
    teams = {ctx.away: [], ctx.home: []}
    m = ((ctx.prior.get("conditions") or {}).get("data") or {}).get("line") or line(ctx, packet(ctx)[0])
    s = None
    if m:
        s = data["scripts"] = scripts(ctx, m)
        sources.append({"path": "data/historical/nflverse/games.csv", "rows_used": "games finished on earlier days"})
        f = m["favorite"] or ctx.home
        summary.append(f"Of {s['games']} games since {SINCE} with a similar line, the favorite won {s['favorite_wins']:.0%}, won by 14 or more {s['favorite_by_14']:.0%}, and {s['one_score']:.0%} ended within one score.")
        summary.append(f"Eight of ten landed between {f} by {s['margin']['high']:g} and " + (f"{ctx.other(f)} by {-s['margin']['low']:g}" if s["margin"]["low"] < 0 else f"{f} by {s['margin']['low']:g}") + f", with a total between {s['total']['low']:g} and {s['total']['high']:g}.")
        data["paths"] = [{"script": f"{f} pulls away", "chance": s["favorite_by_14"]}, {"script": "one score either way", "chance": s["one_score"]}, {"script": f"{ctx.other(f)} wins", "chance": s["underdog_wins"]}]
    else:
        missing.append("game line, so there is no script range")
    try:
        d, r = plays(ctx), roster(ctx).set_index("gsis_id")
        x = leaning(ctx, d[d.posteam.isin([ctx.away, ctx.home])])
        sources.append(_source(ctx, f"pbp_{ctx.season}"))
    except (FileNotFoundError, KeyError) as e:
        missing.append(str(e))
        x, r = pd.DataFrame(columns=["id", "state", "team_plays", "n", "rate"]), pd.DataFrame(columns=["team"])
    out = {p["id"] for p in ((ctx.prior.get("lineup") or {}).get("data") or {}).get("out", [])}
    data["leans"] = {}
    for i, z in x.groupby("id"):
        if i not in r.index or r.team[i] not in teams or i in out or z.n.sum() < 40 or r.position[i] == "QB":
            continue
        z, t = z.set_index("state"), r.team[i]
        base = z.n.sum() / z.team_plays.sum()
        k = {q: round(float(z.rate[q]), 3) for q in STATE if q in z.index and z.team_plays[q] >= 60}
        data["leans"][who(t, r.full_name[i])] = {"per_play": round(float(base), 3), **k, "chances": int(z.n.sum())}
        for q in ("ahead", "behind"):
            if q not in k:
                continue
            ratio = k[q] / base
            err = np.sqrt(base * (1 - base) / z.team_plays[q]) / base
            if abs(ratio - 1) >= .20 and abs(ratio - 1) >= 2 * err:
                more = ratio > 1
                fav = m and m["favorite"]
                likely = bool(fav and m["by"] >= 6 and (q == "ahead") == (t == fav))
                players.setdefault(who(t, r.full_name[i]), []).append({"says": ("up" if more else "down") if likely else "note", "kind": "script", "strength": round(float(min(.6, abs(ratio - 1))), 2),
                    "text": f"He gets {abs(ratio - 1):.0%} {'more' if more else 'less'} work per play when {t} is {STATE[q]}, {int(z.team_plays[q])} team plays" + (", and the line leans that way" if likely else "")})
    fz, src = frozen(ctx)
    if fz is None:
        missing.append(f"frozen projections, so no player ranges ({src})")
    else:
        sources.append(src)
        data["ranges"], wide = {}, []
        for p in fz["players"]:
            if not p.get("q") or p["projection"] <= 0:
                continue
            q = np.array(p["q"], float)
            big = 1 - float(np.interp(1.5 * p["projection"], q, np.arange(5, 100, 5) / 100, left=.05, right=.95))
            v = {"projection": p["projection"], "low": p["low"], "high": p["high"], "spread": round((p["high"] - p["low"]) / p["projection"], 2), "chance_of_half_again": round(big, 2)}
            data["ranges"].setdefault(who(p["team"], p["player"]), {})[p["market"]] = v
            if p["market"] == MAIN.get(p["pos"]) and p["projection"] >= (150 if p["pos"] == "QB" else 25):
                wide.append((v["spread"], p, v))
        wide.sort(key=lambda r: -r[0])
        say = lambda p, v: f"{p['player']} ({v['low']:.0f} to {v['high']:.0f}, middle {v['projection']:.0f})"
        if len(wide) >= 4:
            summary.append(f"Hardest to pin down: {', '.join(say(p, v) for _, p, v in wide[:2])}. Steadiest: {', '.join(say(p, v) for _, p, v in wide[::-1][:2])}.")
            for _, p, v in wide[:2]:
                players.setdefault(who(p["team"], p["player"]), []).append({"says": "note", "kind": "range", "strength": .4, "markets": [p["market"]], "text": f"Wide range: 8 in 10 results fall between {v['low']:.0f} and {v['high']:.0f}"})
    return result("randomness", "MISSING" if not s and not data.get("ranges") else "PARTIAL" if missing else "OK", summary, players, teams, data, sources, missing)
