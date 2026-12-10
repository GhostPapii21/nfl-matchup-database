#!/usr/bin/env python3
"""Turn snap-by-snap charted games into QUARANTINED lessons (refs NFL-98). Shadow only.
Baseline = only plays the charting aligned to a wide pre-snap video view (visibility == snap_wide_view) in charted full games.
Each lesson carries a wk14+ prediction graded by walk_forward/charting_addendum grader. Min 5 plays per bucket, else 'insufficient evidence'."""
import glob, json, os, sys, subprocess
import pandas as pd
FM = '/workspace/rcv-layer/closed_loop/film_mechanisms'
sys.path.insert(0, f'{FM}/walk_forward'); import charting_metrics as M
now = subprocess.run(['date', '+%Y-%m-%dT%H:%M:%S%z'], capture_output=True, text=True).stdout.strip()
pbp = pd.read_parquet(f'{FM}/walk_forward/cache/pbp.parquet'); ftn = pd.read_parquet(f'{FM}/walk_forward/cache/ftn.parquet')
P = M.prep(pbp, ftn)
keys = []; games = []
for f in sorted(glob.glob(f'{FM}/charting/2026_*_plays.csv')):
    c = pd.read_csv(f); g = os.path.basename(f).replace('_plays.csv', ''); games.append(g)
    keys += [(g, int(x)) for x in c[c.visibility == 'snap_wide_view'].play_id]
K = pd.DataFrame(keys, columns=['game_id', 'play_id'])
V = P.merge(K, on=['game_id', 'play_id'])
teams = sorted(set(V.posteam.dropna()) | set(V.defteam.dropna()))
lessons = []
for t in teams:
    for m in M.METRICS:
        r = M.team_metric(V, t, m); side = M.METRICS[m][0]
        gl = sorted(set(V[V[side] == t].game_id))
        base = {"lesson_id": f"charting:{t}:{m}", "team": t, "metric": m, "topic": M.TOPIC[m], "status": "quarantined", "mode": "shadow_only",
                "source": "video-aligned snaps from charting/<game>_plays.csv (scorebug OCR to nflverse pbp) + nflverse pbp/FTN fields",
                "source_pull": "pbp + FTN in walk_forward/cache, pulled 2026-12-10 09:36 ET", "charted_games": gl, "sample": r, "generated_et": now,
                "caveat": "in-sample, 1-3 games; box/PA/motion/blitz come from FTN charting matched to the video snap, not hand-tagged from the broadcast"}
        if r["n_a"] < 5 or r["n_b"] < 5 or r["diff"] is None:
            base.update(lesson="insufficient evidence (bucket < 5 video-visible plays)", prediction=None)
        else:
            a, b = M.METRICS[m][2], M.METRICS[m][3]; sign = ">" if r["diff"] > 0 else "<"
            base.update(lesson=f"{t} {m}: EPA {r['epa_a']:+.3f} ({a}, n={r['n_a']}) vs {r['epa_b']:+.3f} ({b}, n={r['n_b']}) on charted snaps",
                        prediction={"spec": {"team": t, "metric": m, "op": sign, "min_each_bucket": 10}, "rule": f"hit if wk14+ REG diff is {sign} 0 with >=10 plays per bucket"})
        lessons.append(base)
out = {"generated_et": now, "charted_games": games, "video_visible_snaps": int(len(V)), "lessons": lessons,
       "n_testable": sum(1 for l in lessons if l["prediction"]), "n_insufficient": sum(1 for l in lessons if not l["prediction"])}
json.dump(out, open(f'{FM}/charting/CHARTING_LESSONS.json', 'w'), indent=1)
print(games, len(V), out["n_testable"], out["n_insufficient"])
