#!/usr/bin/env python3
"""Per-game mechanism files for NFL 2026 wk1-12 (all 179 games) + film lessons + per-team / per-topic rollups.
Combines: (1) visual review of archived film contact sheets (film_obs.json, written by the reviewing agent per frame timestamp),
(2) AI video-analysis text (w01_w12_evidence.json, research branch; AI-generated, post-game), (3) nflverse pbp + FTN per-game mechanisms,
(4) data-layer lessons. Shadow research only; refs NFL-98/99/100."""
import json, os, re, glob, collections
import pandas as pd
FM = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REPO = os.environ.get("NFL_REPO", "/workspace/wt-film-mech-20261210"); NV = f"{REPO}/data/historical/nflverse"
PBP = (f"{NV}/pbp_2026_w1_13_pulled_20261208T1827ET.parquet", "2026-12-08 6:27 PM ET")
FTN = (f"{NV}/ftn_charting_2026_pulled_20261210T0428Z.parquet", "2026-12-09 11:28 PM ET")
GAMES = (f"{NV}/games_2026_pulled_20261210T0428Z.csv", "2026-12-09 11:28 PM ET")
EVID = (os.path.join(FM, "inputs", "w01_w12_evidence.json"), "branch origin/research/autonomous-learning-20261206 @4cbb5751 (committed 2026-12-06 11:53 AM ET)")
MAN = (os.path.join(FM, "inputs", "manifest.csv"), "nfl-matchup-database main research/film_archive/manifest.csv (merged 2026-12-09)")
os.makedirs(f"{FM}/games", exist_ok=True); os.makedirs(f"{FM}/coverage", exist_ok=True); os.makedirs(f"{FM}/rollups", exist_ok=True)
games = pd.read_csv(GAMES[0]); games = games[(games.season == 2026) & (games.game_type == "REG") & (games.week <= 12)]
pbp = pd.read_parquet(PBP[0]); pbp = pbp[(pbp.week <= 12) & (pbp.season_type == "REG")]
ftn = pd.read_parquet(FTN[0]).rename(columns={"nflverse_game_id": "game_id", "nflverse_play_id": "play_id"})
pbp = pbp.merge(ftn[["game_id", "play_id", "n_defense_box", "n_blitzers", "is_play_action", "is_motion"]], on=["game_id", "play_id"], how="left")
sc = pbp[((pbp["pass"] == 1) | (pbp.rush == 1)) & (pbp.two_point_attempt != 1)].copy()
sc["pressure"] = ((sc.qb_hit == 1) | (sc.sack == 1)).astype(float)
man = pd.read_csv(MAN[0]); man = man[(man.sport == "nfl") & (man.season.astype(str) == "2026")]
ev = json.load(open(EVID[0]))["rows"]
evk = {}
ALIAS = {"LAR": "LA", "WSH": "WAS"}
for r in ev: evk[(int(r["week"]), ALIAS.get(r["away"], r["away"]), ALIAS.get(r["home"], r["home"]))] = r
obs = json.load(open(f"{FM}/film_obs.json")) if os.path.exists(f"{FM}/film_obs.json") else {}
plog = [json.loads(l) for l in open(f"{FM}/film_processing_log.jsonl")]
wide = {}
for r in plog:
    if r.get("sampler") == "wide_v2": wide[r["game_id"]] = r
KEY = re.compile(r"(cover ?[0-6]|man coverage|zone coverage|single.high|two.high|blitz|pressure|play.action|rpo|screen|motion|stunt|outside zone|inside zone|power|counter|gap scheme|trips|bunch|empty|shotgun|under center|tight end|\bTE\b|press|slot|box)", re.I)
def ai_lines(text):
    out = []; sec = "unknown"
    for line in text.splitlines():
        l = line.strip(" -*#\t")
        low = l.lower()
        if low.startswith("observed"): sec = "observed"
        elif low.startswith("inferred"): sec = "inferred"
        elif low.startswith("unknown"): sec = "unknown_label"
        if len(l) > 25 and KEY.search(l): out.append({"label": sec, "text": l[:240]})
    return out
film_games = sorted({g for g in man.game_id.dropna() if g.count("_") >= 3 and int(g.split("_")[1]) <= 12})
json.dump(film_games, open(f"{FM}/coverage/film_games_wk1_12.json", "w"), indent=1)
rows = []
for _, g in games.iterrows():
    gid = g.game_id; d = sc[sc.game_id == gid]
    side = {}
    for t in (g.away_team, g.home_team):
        o = d[d.posteam == t]; p = o[o["pass"] == 1]; r = o[o.rush == 1]; t3 = o[o.down == 3]
        expl = o[((o["pass"] == 1) & (o.yards_gained >= 20)) | ((o.rush == 1) & (o.yards_gained >= 10))].sort_values("yards_gained", ascending=False).head(4)
        side[t] = {"plays": int(len(o)), "epa_play": round(float(o.epa.mean()), 3) if len(o) else "unknown", "success": round(float(o.success.mean()), 3) if len(o) else "unknown",
            "third_down": f"{int(t3.third_down_converted.sum())}/{len(t3)}", "pressure_rate_allowed": round(float(p.pressure.mean()), 3) if len(p) else "unknown",
            "blitz_rate_faced": round(float((p.n_blitzers > 0).mean()), 3) if p.n_blitzers.notna().any() else "unknown",
            "rush_ypc": round(float(r.yards_gained.mean()), 2) if len(r) else "unknown", "avg_box_vs_run": round(float(r.n_defense_box.mean()), 2) if r.n_defense_box.notna().any() else "unknown",
            "play_action_rate": round(float(p.is_play_action.astype(float).mean()), 3) if p.is_play_action.notna().any() else "unknown",
            "explosives": [{"qtr": int(x.qtr), "clock": x.time, "down": (int(x.down) if pd.notna(x.down) else None), "yds": int(x.yards_gained), "desc": str(x.desc)[:160]} for _, x in expl.iterrows()]}
    assets = man[man.game_id == gid]
    e = evk.get((int(g.week), g.away_team, g.home_team))
    ob = obs.get(gid, {})
    fa = bool(ob.get("observations"))
    rec = {"game_id": gid, "week": int(g.week), "away": g.away_team, "home": g.home_team, "score": f"{g.away_team} {g.away_score} - {g.home_team} {g.home_score}",
        "status": "film_analyzed" if fa else ("film_available_not_reviewed" if len(assets) else "data_only"),
        "film": {"assets": [{"asset": a.asset_name, "type": a.type, "release_tag": a.release_tag, "duration_s": a.duration_sec} for _, a in assets.iterrows()],
                 "sampler": wide.get(gid, {}).get("sampler"), "frames_reviewed_at_s": wide.get(gid, {}).get("sample_times_s"), "wide_shot_share": wide.get(gid, {}).get("wide_shot_share"),
                 "reviewed_asset": wide.get(gid, {}).get("asset"), "observations": ob.get("observations", []), "summary": ob.get("summary"), "limits": ob.get("limits")},
        "ai_video_text": ({"source": "w01_w12_evidence.json (AI-written description of the official highlight video; post-game; model not recorded)", "pulled": EVID[1], "video": e["video"], "published_at_utc": e["published_at"], "tactical_lines": ai_lines(e.get("analysis") or "")[:12]} if e else "unknown"),
        "data_mechanisms": {"source": PBP[0].replace(REPO + "/", "nfl-matchup-database:"), "pulled": PBP[1], "ftn_pulled": FTN[1], "by_team": side}}
    json.dump(rec, open(f"{FM}/games/{gid}.json", "w"), indent=1, default=str)
    rows.append({"game_id": gid, "week": int(g.week), "away": g.away_team, "home": g.home_team, "status": rec["status"], "film_types": "|".join(sorted(set(assets.type))) or "none", "has_highlight": bool((assets.type == "highlight").any()), "ai_video_text": bool(e), "film_obs_n": len(ob.get("observations", []))})
cov = pd.DataFrame(rows); cov.to_csv(f"{FM}/coverage/coverage_by_game_wk1_12.csv", index=False)
tm = []
for t in sorted(set(cov.away) | set(cov.home)):
    s = cov[(cov.away == t) | (cov.home == t)]
    tm.append({"team": t, "games": len(s), "games_with_any_film": int((s.film_types != "none").sum()), "games_with_highlight": int(s.has_highlight.sum()), "games_film_analyzed": int((s.status == "film_analyzed").sum()), "games_ai_text": int(s.ai_video_text.sum()), "film_weeks": ",".join(str(w) for w in s[s.film_types != "none"].week)})
pd.DataFrame(tm).to_csv(f"{FM}/coverage/coverage_by_team_wk1_12.csv", index=False)
# film lessons from observations (topic-tagged by the reviewer)
L = []
for gid, ob in obs.items():
    for o in ob.get("observations", []):
        for tp in o.get("topics", []):
            L.append({"lesson_id": f"{tp}:{o.get('team', gid)}:film:{gid}:{o['t']}", "topic": tp, "scope": o.get("team", "league"), "mechanism": o["obs"],
                "evidence": [{"source": f"film {gid} (GhostPapii21/nfl-film-archive)", "pulled": wide.get(gid, {}).get("processed_at_et", "unknown")}],
                "film_evidence": [{"game_id": gid, "asset": wide.get(gid, {}).get("asset"), "timestamp_s": o["t"], "observation": o["obs"]}],
                "sample_size": {"frames": 1}, "status": "shadow_quarantined", "applies_to_sims": False,
                "walk_forward": {"pre_registered": True, "test_weeks": "2026 wk14+", "promotion": "Rico approval in APPROVALS.json"}})
json.dump({"built_by": "film_mechanisms/tools/build_games.py", "lessons": L}, open(f"{FM}/film_lessons_wk1_12.json", "w"), indent=1)
# rollups
dl = json.load(open(f"{FM}/data_layer/lessons_data_wk1_12.json"))["lessons"] + L
byt = collections.defaultdict(list); byp = collections.defaultdict(list)
for l in dl:
    byp[l["topic"]].append(l); byt[l["scope"].split(":")[0].split("_vs_")[0]].append(l)
for t, ls in byt.items():
    with open(f"{FM}/rollups/team_{t}.md", "w") as f:
        f.write(f"# {t} — mechanisms, wk1-12 2026 (shadow, quarantined)\n\n")
        for l in sorted(ls, key=lambda x: x["topic"]):
            src = "; ".join(f"{e['source']} ({e['pulled']})" for e in l["evidence"])
            f.write(f"- **{l['topic']}** {l['mechanism']}  \n  _n={json.dumps(l['sample_size'])}; {src}_\n")
for tp, ls in byp.items():
    with open(f"{FM}/rollups/topic_{tp}.md", "w") as f:
        f.write(f"# {tp} — wk1-12 2026 (shadow, quarantined)\n\n")
        for l in sorted(ls, key=lambda x: (not x["scope"].startswith("league"), x["scope"])):
            f.write(f"- [{l['scope']}] {l['mechanism']}\n")
print(cov.status.value_counts().to_dict(), "film lessons", len(L))
