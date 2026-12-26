"""Weather, roof, rest, travel and the game line. Wind of 15 mph or more is the only weather effect that held up in our tests."""
from __future__ import annotations

import math

from engines.spatial.weather_week import RETRACTABLE
from one_model.contract import result, utc, who
from one_model.lineup import packet, saved
from pregame.weather import INDOOR, STADIUM

ZONE = {**dict.fromkeys("ATL BAL BUF CAR CIN CLE DET IND JAX MIA NE NYG NYJ PHI PIT TB WAS".split(), 0), **dict.fromkeys("CHI DAL GB HOU KC MIN NO TEN".split(), 1), **dict.fromkeys("ARI DEN".split(), 2), **dict.fromkeys("LA LAC LV SEA SF".split(), 3)}
WINDY = 15


def miles(a, b):
    (x, y), (u, v) = (tuple(map(math.radians, STADIUM[t])) for t in (a, b))
    h = math.sin((u - x) / 2) ** 2 + math.cos(x) * math.cos(u) * math.sin((v - y) / 2) ** 2
    return 3959 * 2 * math.asin(math.sqrt(h))


def line(ctx, pk=None):
    """{"favorite", "by", "total", "implied"} from the packet, else the week intel file. The packet's home_spread is the bettor's number: +9.5 means the home team gets points."""
    for d, k in ((pk, "market"), (saved(ctx, f"runs/week_intel_{ctx.season}_wk{ctx.week:02d}/{ctx.game_id}.json", "generated_utc")[0], "market_snapshot")):
        m = (d or {}).get(k) or {}
        h, t = m.get("home_spread"), m.get("total")
        if h is not None and t is not None and h == h and t == t:
            return {"favorite": ctx.home if h < 0 else ctx.away if h > 0 else None, "by": abs(h), "total": t, "home_favored_by": -h,
                    "implied": {ctx.home: round((t - h) / 2, 1), ctx.away: round((t + h) / 2, 1)}, "source": m.get("source")}
    return None


def build(ctx):
    pk, src = packet(ctx)
    missing, sources, summary, players, teams = [], [], [], {}, {ctx.away: [], ctx.home: []}
    if pk is None:
        missing.append(src)
        pk = {}
    else:
        sources.append(src)
    now = lambda f: not f.get("kickoff_utc") or utc(f["kickoff_utc"]) == ctx.kickoff_utc      # a moved game leaves forecasts for the old day behind
    wx = pk.get("weather") or {}
    if not now(wx):
        missing.append("weather: the packet's forecast is for another kickoff time")
        wx = {}
    slate, s2 = saved(ctx, f"runs/blueprint_slate_{ctx.season}_wk{ctx.week:02d}/weather.json", "retrieved_utc")
    if slate:
        f = (slate["games"].get(ctx.game_id) or {}).get("forecast") or {}
        if f.get("status") in ("OK", "INDOOR") and now(f) and (wx.get("status") != "OK" or utc(f.get("retrieved_utc", slate["retrieved_utc"])) > utc(wx["retrieved_utc"])) and utc(f.get("retrieved_utc", slate["retrieved_utc"])) <= ctx.as_of:
            wx = f
            sources.append(s2)
    game, roof = pk.get("game") or {}, str((pk.get("game") or {}).get("roof") or wx.get("roof") or "").lower()
    site = str(game.get("site") or "Home")
    data = {"roof": roof or None, "surface": game.get("surface"), "site": site, "weather": wx or None, "wind_flag": False}
    if roof in INDOOR or wx.get("status") == "INDOOR":
        data["indoor"] = True
        summary.append("Indoors, so weather does not matter.")
    elif wx.get("status") == "OK":
        a, g = wx["at_kickoff"], wx["during_game"]
        maybe = ctx.home in RETRACTABLE
        data["indoor"] = None if maybe else False
        summary.append(f"Forecast at kickoff: {a['temp_f']} degrees, wind {a['wind_mph']:.0f} mph, {a['precip_chance_pct']}% chance of rain or snow" + (". The roof can close, and it has not been confirmed either way." if maybe else "."))
        if maybe:
            missing.append(f"{ctx.home} roof open or closed")
        if g["wind_mph_max"] >= WINDY:
            data["wind_flag"] = True
            text = f"Wind up to {g['wind_mph_max']:.0f} mph. At {WINDY} or more, teams lost about 17 receiving yards and 2 points of catch rate"
            summary.append(text + ".")
            for t in (ctx.away, ctx.home):
                teams[t].append({"says": "down", "kind": "wind", "strength": .4, "text": text})
                depth = (((ctx.prior.get("lineup") or {}).get("data") or {}).get("depth") or {}).get(t) or {}
                for k in ("qb", "wr1", "wr2", "wr3", "te"):
                    for p in depth.get(k, [])[:1]:
                        players[who(t, p["name"])] = [{"says": "down", "kind": "wind", "strength": .2 if maybe else .4, "text": text, "markets": ["pass_yds"] if k == "qb" else ["rec_yds", "receptions"]}]
        elif g["precip_chance_pct_max"] >= 50:
            summary.append("Rain or snow is likely. We have not proven an effect below 15 mph of wind, so it is a note only.")
    elif not any(m.startswith("weather") for m in missing):
        missing.append(f"weather: {wx.get('status') or 'no forecast saved'}")
    rest = {ctx.away: game.get("away_rest_days"), ctx.home: game.get("home_rest_days")}
    data["rest_days"] = rest
    if None not in rest.values():
        gap = rest[ctx.home] - rest[ctx.away]
        summary.append(f"Rest: {ctx.away} {rest[ctx.away]} days, {ctx.home} {rest[ctx.home]}." + (f" {ctx.home if gap > 0 else ctx.away} has {abs(gap)} more." if abs(gap) >= 3 else ""))
    else:
        missing.append("rest days")
    if site == "Home" and ctx.away in STADIUM and ctx.home in STADIUM:
        z = ZONE[ctx.home] - ZONE[ctx.away]
        data["travel_miles"], data["time_zones"] = round(miles(ctx.away, ctx.home)), z
        summary.append(f"{ctx.away} travels about {data['travel_miles']:,} miles" + (f" and {abs(z)} time zone{'s' if abs(z) > 1 else ''} {'west' if z > 0 else 'east'}." if z else ", same time zone."))
    else:
        missing.append("travel, because this is not at the home team's stadium")
    m = data["line"] = line(ctx, pk)
    if m:
        summary.append((f"{m['favorite']} is favored by {m['by']:g}" if m["favorite"] else "The game is a pick'em") + f" with a total of {m['total']:g}. That implies {ctx.away} {m['implied'][ctx.away]:g}, {ctx.home} {m['implied'][ctx.home]:g}. This is a schedule feed line, not a quote from one book.")
    else:
        missing.append("game line")
    return result("conditions", "MISSING" if not pk and not data["weather"] and not m else "PARTIAL" if missing else "OK", summary, players, teams, data, sources, missing)
