#!/usr/bin/env python3
"""idcheck.py <tag> <asset> <label> [t1,t2,...]: download ONE asset to /workspace/tmp/film_work/id/, grab 4 frames (or given times),
tile 4x1 at 256px for visual identification, delete the temp download. refs NFL-98. Originals stay on GitHub."""
import os, shutil, subprocess, sys, glob, json, time
tag, asset, label = sys.argv[1:4]
times = [float(x) for x in sys.argv[4].split(",")] if len(sys.argv) > 4 else None
work = "/workspace/tmp/film_work/id"; out = "/workspace/rcv-layer/closed_loop/film_mechanisms/frames_local/_idcheck"
os.makedirs(work, exist_ok=True); os.makedirs(out, exist_ok=True)
if shutil.disk_usage("/workspace").free / 1e9 < 12: print("LOW_DISK"); sys.exit(4)
v = os.path.join(work, asset)
subprocess.run(["gh", "release", "download", "-R", "GhostPapii21/nfl-film-archive", tag, "-p", asset, "-D", work, "--clobber"], check=True)
dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", v], capture_output=True, text=True).stdout.strip())
times = times or [dur * f for f in (0.2, 0.4, 0.6, 0.8)]
for i, t in enumerate(times):
    subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-ss", str(t), "-i", v, "-frames:v", "1", "-vf", f"scale=256:144,drawtext=text='{label} t={int(t)}':x=2:y=2:fontsize=12:fontcolor=yellow:box=1:boxcolor=black", f"{work}/f_{i:02d}.jpg"])
n = len(times)
subprocess.run(["ffmpeg", "-nostdin", "-loglevel", "error", "-y", "-pattern_type", "glob", "-i", f"{work}/f_*.jpg", "-vf", f"tile=4x{(n+3)//4}", "-frames:v", "1", "-q:v", "5", f"{out}/{label}.jpg"])
for f in glob.glob(f"{work}/f_*.jpg"): os.remove(f)
os.remove(v)
print(json.dumps({"label": label, "asset": asset, "duration_s": round(dur, 1), "times": [int(t) for t in times], "at_et": time.strftime("%Y-%m-%d %H:%M %Z")}))
