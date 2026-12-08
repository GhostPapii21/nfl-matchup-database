"""Sunday (2026-12-06) slate readiness for the extension: what exists now and what must run after inactives."""
import glob, json, os, sys
import pandas as pd
W = sys.argv[1]   # weather json
wx = json.load(open(W))["games"]
g = pd.read_csv("data/historical/nflverse/games.csv"); g = g[(g.season == 2026) & (g.week == 13) & (g.gameday >= "2026-12-06")]
prof = "runs/ext/profiles_2026-12-03/coverage_manifest.json"
out = {"built_utc": pd.Timestamp.now("UTC").isoformat(), "profiles_all_32_defenses": os.path.exists(prof), "games": {}}
for r in g.itertuples():
    f = f"dashboard/engine_feed/{r.game_id}.json"
    feed = json.load(open(f)) if os.path.exists(f) else None
    w = wx.get(r.game_id, {})
    out["games"][r.game_id] = {
        "kickoff_et": f"{r.gameday} {r.gametime}", "roof": w.get("roof_status"),
        "weather": (w.get("forecast") or {}).get("during_game"), "gust_mph_max": (w.get("gridpoint") or {}).get("gust_mph_max"),
        "wind_15_rule_applies": bool(((w.get("forecast") or {}).get("during_game") or {}).get("wind_mph_max", 0) >= 15),
        "engine_feed_on_main": bool(feed), "feed_built_utc": feed.get("built_utc") if feed else None,
        "feed_engines": list(feed.get("engines", {})) if feed else [],
        "status": "READY_FOR_RERUN_AFTER_INACTIVES" if feed else "BLOCKED_NO_FEED: no engine feed on main yet; earlier notes say sim_v7 stops when the listed starting QB is excluded (Purdy, Beck, Maye) - check the board QB, then run the commands below",
        "rerun": [f"python3 -m engines.sim_v7.cli run --game {r.game_id} --n 100000 --out runs/sun/sim_v7 --cutoff 2026-12-06",
                  f"python3 -m engines.spatial.slate --frozen runs/sun/sim_v7 --cutoff 2026-12-06 --n 100000 --out runs/sun/sp --games {r.game_id}",
                  f"PYTHONPATH=. python3 -m engines.dooe.slate --frozen runs/sun/sim_v7 --cutoff 2026-12-06 --n 100000 --out runs/sun/dooe --games {r.game_id}",
                  f"python3 -m engines.spatial.case_study --game {r.game_id} --sim-dir runs/sun/sim_v7 --dooe-dir runs/sun/dooe --cutoff 2026-12-06 --out runs/sun/case",
                  f"python3 -m engines.spatial.heatmap_page --profiles runs/sun/profiles --case runs/sun/case/{r.game_id}.case_study.json --teams {r.away_team} {r.home_team} --out runs/sun/dashboard_{r.game_id}"]}
json.dump(out, open(sys.argv[2], "w"), indent=1, default=str)
for k, v in out["games"].items(): print(k, v["status"][:30], v["roof"], v["weather"], v["wind_15_rule_applies"])
