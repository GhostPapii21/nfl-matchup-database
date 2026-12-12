#!/usr/bin/env python3
"""film_sheet.py <game_id> <release_tag> <asset_name> <label> [start_sec] [span_sec] [n_frames]
Downloads ONE archived asset to /workspace/tmp/film_work/<game_id>/, samples evenly spaced frames,
tiles them into a contact sheet for visual review, logs it, then deletes ONLY that temporary download.
Originals stay on GitHub (GhostPapii21/nfl-film-archive release assets). refs NFL-98/99/100. Shadow research only."""
import json, os, shutil, subprocess, sys, time, glob
gid, tag, asset, label = sys.argv[1:5]
start = int(sys.argv[5]) if len(sys.argv) > 5 else 0
span = int(sys.argv[6]) if len(sys.argv) > 6 else 0
n = int(sys.argv[7]) if len(sys.argv) > 7 else 16
work = f"/workspace/tmp/film_work/{gid}"
out = f"/workspace/rcv-layer/closed_loop/film_mechanisms/frames_local/{gid}"
log = "/workspace/rcv-layer/closed_loop/film_mechanisms/film_processing_log.jsonl"
os.makedirs(work, exist_ok=True); os.makedirs(out, exist_ok=True)
free_gb = shutil.disk_usage("/workspace").free / 1e9
if free_gb < 12:
    print("LOW_DISK", round(free_gb, 1)); sys.exit(4)
v = os.path.join(work, asset)
if not os.path.exists(v):
    subprocess.run(["gh", "release", "download", "-R", "GhostPapii21/nfl-film-archive", tag, "-p", asset, "-D", work, "--clobber"], check=True)
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", v], capture_output=True, text=True).stdout.strip())
if span <= 0: span = int(dur) - start
step = max(1, span // (n + 1))
for f in glob.glob(f"{out}/f_{label}_*.jpg"): os.remove(f)
times = []
for i in range(1, n + 1):
    t = start + i * step
    times.append(t)
    fn = f"{out}/f_{label}_{i:02d}.jpg"
    vf = f"scale=400:-2,drawtext=text='t={t}':x=4:y=4:fontsize=20:fontcolor=yellow:box=1:boxcolor=black"
    r = subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", str(t), "-i", v, "-frames:v", "1", "-vf", vf, fn])
    if r.returncode != 0:
        subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", str(t), "-i", v, "-frames:v", "1", "-vf", "scale=400:-2", fn])
cols = 4; rows = (n + cols - 1) // cols
sheet = f"{out}/sheet_{label}.jpg"
subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-pattern_type", "glob", "-i", f"{out}/f_{label}_*.jpg", "-vf", f"tile={cols}x{rows}", "-frames:v", "1", "-q:v", "5", sheet], check=True)
for f in glob.glob(f"{out}/f_{label}_*.jpg"): os.remove(f)
rec = {"game_id": gid, "asset": asset, "release_tag": tag, "duration_s": round(dur, 1), "sample_times_s": times,
       "sheet": sheet, "processed_at_et": time.strftime("%Y-%m-%d %H:%M %Z")}
with open(log, "a") as fh: fh.write(json.dumps(rec) + "\n")
os.remove(v)
try: os.rmdir(work)
except OSError: pass
print(json.dumps(rec))
