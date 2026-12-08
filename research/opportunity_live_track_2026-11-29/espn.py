"""ESPN public box scores (no key) for completed games: receiving and rushing yards per player."""
import json, re, urllib.request, time
UA = {"User-Agent": "research-client/1.0"}
ALIAS = {"WSH": "WAS", "LAR": "LA"}
def get(u):
    for i in range(3):
        try: return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60).read())
        except Exception as e: err = e; time.sleep(2)
    raise err
games = json.load(open("games.json"))
out = {}
for wk in sorted({g["week"] for g in games}):
    sb = get(f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/scoreboard?dates=2026&seasontype=2&week={wk}")
    ev = {}
    for e in sb["events"]:
        c = e["competitions"][0]["competitors"]
        t = {x["homeAway"]: ALIAS.get(x["team"]["abbreviation"], x["team"]["abbreviation"]) for x in c}
        ev[f"2026_{wk:02d}_{t['away']}_{t['home']}"] = (e["id"], e["status"]["type"]["completed"])
    for g in [g for g in games if g["week"] == wk]:
        if g["game_id"] not in ev: print("no event", g["game_id"]); continue
        eid, done = ev[g["game_id"]]
        if not done: print("not final", g["game_id"]); continue
        s = get(f"https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event={eid}")
        pl = {}
        for tm in s["boxscore"].get("players", []):
            ab = ALIAS.get(tm["team"]["abbreviation"], tm["team"]["abbreviation"])
            for cat in tm["statistics"]:
                if cat["name"] not in ("receiving", "rushing"): continue
                keys = cat["keys"]
                for a in cat["athletes"]:
                    st = dict(zip(keys, a["stats"]))
                    nm = a["athlete"]["displayName"]
                    e = pl.setdefault(nm, {"team": ab})
                    try:
                        if cat["name"] == "receiving":
                            e["rec_yds"] = int(st.get("receivingYards", 0)); e["rec"] = int(st.get("receptions", 0)); e["tgt"] = int(st.get("receivingTargets", 0) or 0)
                        else:
                            e["rush_yds"] = int(st.get("rushingYards", 0)); e["car"] = int(st.get("rushingAttempts", 0))
                    except ValueError: pass
        out[g["game_id"]] = pl
json.dump(out, open("actuals_espn.json", "w"))
print(len(out), "games with box scores")
