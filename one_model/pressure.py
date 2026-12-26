"""Pressure, coverage and sustaining drives: how often each defense blitzes and gets home, how the quarterback handles it, and whether each offense can stay on the field."""
from __future__ import annotations

import pandas as pd

from analytics import pit_data as D
from one_model.contract import result, who
from one_model.opportunity import _read, _source, plays

FEW = 40              # dropbacks against the blitz before we describe a quarterback by them
PER = {"third_down": "third downs converted", "series": "new sets of downs won", "plays": "plays per drive", "yards": "yards per drive", "points": "points per drive", "three_out": "drives of three plays or fewer without a score"}


def _rank(v, team, high_first=True):
    return int(v.rank(ascending=not high_first, method="min")[team])


def blitz(ctx, d):
    """Dropbacks with the charted number of blitzers."""
    f = _read(ctx.root, "ftn_2026", ("nflverse_game_id", "nflverse_play_id", "season", "week", "n_blitzers", "n_pass_rushers"))
    f = f[(f.season == ctx.season) & (f.week < ctx.week) & f.n_pass_rushers.gt(0)]
    b = d[(d.qb_dropback == 1)].merge(f, left_on=["game_id", "play_id"], right_on=["nflverse_game_id", "nflverse_play_id"])
    return b.assign(blitzed=b.n_blitzers > 0)


def pressure(ctx):
    """Charted pressures on each passer, one row per game. The two sides of a game are read from the same row, so nothing is counted twice."""
    p = D.pfr("pass", ctx.season)
    return p[(p.week < ctx.week) & (p.avail_ts <= pd.Timestamp(ctx.as_of))]


def drives(d):
    """One row per drive: how long it lasted and what it was worth."""
    g = d.groupby(["game_id", "posteam", "defteam", "fixed_drive"]).agg(plays=("play_id", "size"), yards=("yards_gained", "sum"), result=("fixed_drive_result", "first")).reset_index()
    g["points"] = g.result.map({"Touchdown": 7, "Field goal": 3}).fillna(0)
    g["three_out"] = ((g.plays <= 3) & g.result.eq("Punt")) * 1.0
    return g


def sustain(d, side):
    """Season rates by team, for the offense (`posteam`) or against the defense (`defteam`)."""
    d = d[d.qb_kneel != 1]
    third = d[(d.down == 3)]
    s = d.drop_duplicates(["game_id", "posteam", "series"])
    g = drives(d).groupby(side)
    return pd.DataFrame({"third_down": third.groupby(side).third_down_converted.mean(), "series": s.groupby(side).series_success.mean(), "plays": g.plays.mean(), "yards": g.yards.mean(), "points": g.points.mean(), "three_out": g.three_out.mean(), "drives": g.size(), "thirds": third.groupby(side).size()})


def build(ctx):
    try:
        d = plays(ctx)
    except (FileNotFoundError, KeyError) as e:
        return result("pressure", "MISSING", missing=[str(e)])
    if not {ctx.away, ctx.home} <= set(d.posteam):
        return result("pressure", "MISSING", missing=[f"no earlier games stored for both teams before week {ctx.week}"])
    qbs = ((ctx.prior.get("lineup") or {}).get("data") or {}).get("qb") or {}
    notes = ["man and zone by play is not free for 2026, so season team rates are used"]
    missing, summary, players, sources = [], [], {}, [_source(ctx, f"pbp_{ctx.season}")]
    teams = {ctx.away: [], ctx.home: []}
    b = blitz(ctx, d)
    sources.append(_source(ctx, "ftn_2026"))
    rate, faced = b.groupby("defteam").blitzed.mean(), b.groupby("posteam").blitzed.mean()
    op = pressure(ctx)
    backs = d[d.qb_dropback == 1]
    n = backs[backs.game_id.isin(set(op.game_id))]
    made = op.groupby("opponent").times_pressured.sum() / n.groupby("defteam").size()
    allowed = op.groupby("team").times_pressured.sum() / n.groupby("posteam").size()
    sources.append({"path": "data/historical/nflverse/pfr_advstats", "rows_used": f"games before week {ctx.week}, known two days after each"})
    cov = D.sharp_coverage()
    cov = cov[(cov.season == ctx.season) & (cov.avail_ts <= pd.Timestamp(ctx.as_of))].sort_values("avail_ts").drop_duplicates("team", keep="last").set_index("team")
    if len(cov):
        sources.append({"path": "data/coverage/sharp_coverage_2026.csv", "made_at": cov.avail_ts.max().isoformat()})
    O, A = sustain(d, "posteam"), sustain(d, "defteam")
    league = O.mean()
    data = {"defense": {}, "quarterback": {}, "sustain": {}, "league": {k: round(float(v), 3) for k, v in league.items() if k in PER} | {"blitz": round(float(b.blitzed.mean()), 3)}}
    for t in (ctx.away, ctx.home):
        o = ctx.other(t)                                                    # t has the ball, o defends
        z = b[b.defteam == o]
        q = {"blitz_rate": round(float(rate[o]), 3), "blitz_rank": _rank(rate, o), "dropbacks": len(z)}
        q |= {"pressure_rate": round(float(made[o]), 3), "pressure_rank": _rank(made, o)} if o in made and made[o] == made[o] else {}
        text = f"{o} blitzes on {q['blitz_rate']:.0%} of dropbacks, rank {q['blitz_rank']} of 32"
        text += f", and gets pressure on {q['pressure_rate']:.0%}, rank {q['pressure_rank']}" if "pressure_rate" in q else ""
        if o in cov.index:
            c = cov.loc[o]
            q |= {"man": float(c.man_pct), "zone": float(c.zone_pct), "one_high": float(c.mofc_pct), "two_high": float(c.mofo_pct), "coverage_as_of": str(c.source_updated)}
            text += f". It plays man on {c.man_pct:.0f}% and zone on {c.zone_pct:.0f}% (through {c.source_updated})"
        else:
            missing.append(f"{o} man and zone rates")
        data["defense"][o] = q
        summary.append(text + ".")

        i = qbs.get(t) or {}
        v = b[b.passer_player_id == i.get("id")]
        v = v[v.epa.notna()]
        x, y = v[v.blitzed], v[~v.blitzed]
        if i and len(x) >= FEW and len(y) >= FEW:
            lg = b.groupby("blitzed").epa.mean()
            gap = float((x.epa.mean() - lg[True]) - (y.epa.mean() - lg[False]))
            r = {"name": i["name"], "blitzed": len(x), "epa_blitzed": round(float(x.epa.mean()), 3), "epa_not": round(float(y.epa.mean()), 3), "yards_blitzed": round(float(x[x.sack != 1].yards_gained.mean()), 2), "yards_not": round(float(y[y.sack != 1].yards_gained.mean()), 2), "sacked_blitzed": round(float(x.sack.mean()), 3), "gap_against_league": round(gap, 3)}
            data["quarterback"][t] = r
            summary.append(f"{i['name']} against the blitz: {r['epa_blitzed']:+.2f} points a dropback over {len(x)}, and {r['epa_not']:+.2f} over {len(y)} without one. Against {o} he should see it on about {rate[o]:.0%}.")
            heavy, light = q["blitz_rank"] <= 8, q["blitz_rank"] >= 25
            if (heavy or light) and abs(gap) >= .10:
                up = (gap > 0) == heavy
                players.setdefault(who(t, i["name"]), []).append({"says": "up" if up else "down", "kind": "blitz", "strength": round(min(.5, abs(gap)), 2), "markets": ["pass_yds"],
                    "text": f"{o} blitzes {'a lot' if heavy else 'rarely'} (rank {q['blitz_rank']}) and he is {'better' if gap > 0 else 'worse'} than most when blitzed, {len(x)} dropbacks"})
        elif i:
            notes.append(f"{i['name']} has only {len(x)} charted dropbacks against the blitz" if len(x) < FEW else f"{i['name']} has only {len(y)} without a blitz")
        if t in allowed and "pressure_rank" in q:
            k = _rank(allowed, t)                                           # 1 = pressured most
            data["quarterback"].setdefault(t, {"name": i.get("name")}).update(pressured=round(float(allowed[t]), 3), pressured_rank=k)
            if k <= 10 and q["pressure_rank"] <= 10:
                e = {"says": "down", "kind": "pressure", "strength": .5, "text": f"{t} passers are pressured on {allowed[t]:.0%} of dropbacks (rank {k}) and {o} gets there on {q['pressure_rate']:.0%} (rank {q['pressure_rank']})"}
                teams[t].append(e)
                if i:
                    players.setdefault(who(t, i["name"]), []).append(e | {"markets": ["pass_yds"]})
            elif k >= 23 and q["pressure_rank"] >= 23:
                e = {"says": "up", "kind": "pressure", "strength": .5, "text": f"{t} passers are rarely pressured ({allowed[t]:.0%}, rank {k}) and {o} rarely gets there ({q['pressure_rate']:.0%}, rank {q['pressure_rank']})"}
                teams[t].append(e)
                if i:
                    players.setdefault(who(t, i["name"]), []).append(e | {"markets": ["pass_yds"]})

        s = {c: {"offense": round(float(O.loc[t, c]), 3), "offense_rank": _rank(O[c], t, c != "three_out"), "defense_allows": round(float(A.loc[o, c]), 3), "defense_rank_most_allowed": _rank(A[c], o, c != "three_out"),
                 "expected": round(float(O.loc[t, c] + A.loc[o, c] - league[c]), 3)} for c in PER}
        s |= {"drives": int(O.loc[t, "drives"]), "drives_against": int(A.loc[o, "drives"]), "third_downs": int(O.loc[t, "thirds"])}
        z = float((s["series"]["expected"] - league["series"]) / O["series"].std() + (s["points"]["expected"] - league["points"]) / O["points"].std()) / 2
        s["call"] = "should sustain drives" if z >= 1 else "should struggle to sustain drives" if z <= -1 else "is a little better than average at sustaining drives here" if z >= .5 else "is a little worse than average at sustaining drives here" if z <= -.5 else "is about average at sustaining drives here"
        s["score"] = round(float(z), 2)
        data["sustain"][t] = s
        summary.append(f"{t} {s['call']}: converts {s['third_down']['offense']:.0%} of {s['third_downs']} third downs (rank {s['third_down']['offense_rank']}) and {o} allows {s['third_down']['defense_allows']:.0%}. "
                       f"It runs {s['plays']['offense']:.1f} plays and scores {s['points']['offense']:.1f} points a drive over {s['drives']} drives, and {o} allows {s['plays']['defense_allows']:.1f} and {s['points']['defense_allows']:.1f}.")
        if abs(z) >= 1:
            teams[t].append({"says": "up" if z > 0 else "down", "kind": "sustain", "strength": round(min(1, abs(z) / 2.5), 2), "text": f"{t} {s['call']} against {o}"})
    return result("pressure", "PARTIAL" if missing else "OK", summary, players, teams, data, sources, missing + notes)
