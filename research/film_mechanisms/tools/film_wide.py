#!/usr/bin/env python3
"""film_wide.py <game_id> <release_tag> <asset_name> <label> [n_frames]
v2 sampler: decodes ONE archived asset at 0.5 fps (64x36 thumbnails), scores each frame by green-field fraction
(wide/all-22-like broadcast shots, where formation, box and shell are visible), picks the n widest shots spread
across the video, extracts them at 400px and tiles a contact sheet. Deletes only the temporary download.
Originals stay on GitHub (GhostPapii21/nfl-film-archive). refs NFL-98/99/100. Shadow research only."""
import json, os, shutil, subprocess, sys, time, glob
import numpy as np
gid, tag, asset, label = sys.argv[1:5]
n = int(sys.argv[5]) if len(sys.argv) > 5 else 16
work = f"/workspace/tmp/film_work/{gid}"
out = f"/workspace/rcv-layer/closed_loop/film_mechanisms/frames_local/{gid}"
log = "/workspace/rcv-layer/closed_loop/film_mechanisms/film_processing_log.jsonl"
os.makedirs(work, exist_ok=True); os.makedirs(out, exist_ok=True)
if shutil.disk_usage("/workspace").free / 1e9 < 12:
    print("LOW_DISK"); sys.exit(4)
v = os.path.join(work, asset)
if not os.path.exists(v):
    subprocess.run(["gh", "release", "download", "-R", "GhostPapii21/nfl-film-archive", tag, "-p", asset, "-D", work, "--clobber"], check=True)
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", v], capture_output=True, text=True).stdout.strip())
raw = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-i", v, "-vf", "fps=0.5,scale=64:36", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
fr = np.frombuffer(raw, dtype=np.uint8).reshape(-1, 36, 64, 3).astype(int)
r, g, b = fr[..., 0], fr[..., 1], fr[..., 2]
green = ((g > r + 6) & (g > b + 6) & (g > 50)).mean(axis=(1, 2))
ts = np.arange(len(green)) * 2.0
# wide shots with players: field dominates but is not empty turf (0.40-0.85 green); spread evenly in time
cand = [i for i in range(len(green)) if 0.40 <= green[i] <= 0.85]
if len(cand) > n:
    pick = [cand[int(k * (len(cand) - 1) / (n - 1))] for k in range(n)]
else:
    pick = cand
for f in glob.glob(f"{out}/w_{label}_*.jpg"): os.remove(f)
times = []
for k, i in enumerate(pick):
    t = float(ts[i]) + 0.5; times.append(round(t, 1))
    vf = f"scale=400:-2,drawtext=text='t={int(t)}':x=4:y=4:fontsize=20:fontcolor=yellow:box=1:boxcolor=black"
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", str(t), "-i", v, "-frames:v", "1", "-vf", vf, f"{out}/w_{label}_{k:02d}.jpg"])
sheet = f"{out}/wide_{label}.jpg"
if pick:
    rows = (len(pick) + 3) // 4
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-pattern_type", "glob", "-i", f"{out}/w_{label}_*.jpg", "-vf", f"tile=4x{rows}", "-frames:v", "1", "-q:v", "5", sheet], check=True)
for f in glob.glob(f"{out}/w_{label}_*.jpg"): os.remove(f)
rec = {"game_id": gid, "asset": asset, "release_tag": tag, "sampler": "wide_v2", "duration_s": round(dur, 1), "frames_scanned": int(len(green)),
       "wide_shot_share": round(float(((green >= 0.40) & (green <= 0.85)).mean()), 3), "sample_times_s": times, "sheet": sheet if pick else None,
       "processed_at_et": time.strftime("%Y-%m-%d %H:%M %Z")}
with open(log, "a") as fh: fh.write(json.dumps(rec) + "\n")
os.remove(v)
try: os.rmdir(work)
except OSError: pass
print(json.dumps(rec)[:300])
