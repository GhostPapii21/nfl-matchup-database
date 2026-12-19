"""Ghost6 sampled-frame film path: official NFL.com highlight -> frames -> scorebug OCR -> play-by-play alignment -> notes.

Steps (frames live outside the repo, e.g. /tmp/film/<game_id>/):
  node tools/film_frames/capture_nflcom.js <nfl_com url> <dir> 1.5     # one frame every 1.5 s
  python -m engines.film_frames ocr   --dir <dir>                      # read the broadcast scorebug (rapidocr_onnxruntime)
  python -m engines.film_frames match --dir <dir> --game <game_id>     # frame -> pbp play via quarter + clock (+ down & distance)
  python -m engines.film_frames sheets --dir <dir>                     # contact sheets (2 frames per play) + plays.json
  (Ghost6 looks at the sheets and writes notes/<game_id>.json; see research/film_frames/README.md)
  python -m engines.film_frames convert --dir <dir> --game <game_id> --notes <notes.json>
      -> research/film_intake/<s>_wkNN/<game_id>.ghost6_frames.json, then engines.film_intake verifies it vs pbp.

Honesty rules: this is sampled stills, not continuous full-motion film. Clock/down come from OCR of the
broadcast graphic. Names come from on-screen nameplates or a jersey-number roster lookup and say which.
Anything not shown on screen is left null, never filled from the play-by-play.
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "research" / "film_learning"
PLAY_TYPES = ["pass", "run", "punt", "field_goal", "kickoff", "extra_point", "qb_kneel", "qb_spike"]
CLOCK = re.compile(r"^(\d{1,2}):(\d{2})$")
DD = re.compile(r"^(1ST|2ND|3RD|4TH)\s*&\s*(\d+|GOAL|GL)$")


# ---------- OCR ----------
def ocr_dir(d: str, band: float = 0.65) -> dict:
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    import numpy as np
    from PIL import Image
    from rapidocr_onnxruntime import RapidOCR
    eng, out = RapidOCR(), {}
    for f in sorted(glob.glob(f"{d}/f_*.jpg")):
        im = Image.open(f)
        w, h = im.size
        y0 = int(h * band)
        r, _ = eng(np.asarray(im.crop((0, y0, w, h))))
        out[os.path.basename(f)] = [[x[1], round(float(np.mean([p[0] for p in x[0]])) / w, 3),
                                     round((y0 + float(np.mean([p[1] for p in x[0]]))) / h, 3)] for x in (r or [])]
    Path(d, "ocr.json").write_text(json.dumps(out))
    return out


# ---------- scorebug parsing ----------
def qnorm(s: str):
    s = s.upper().replace("5", "S").replace("$", "S")
    m = re.match(r"^([1-4])(ST|ND|RD|TH)$", s)
    return int(m.group(1)) if m else (5 if s == "OT" else None)


def read_scorebug(tokens, y_min: float = 0.78):
    """tokens = [[text, x_frac, y_frac], ...] -> {"q", "clock" (s left in quarter), "dd"} or None."""
    band = [t for t in tokens if t[2] > y_min]
    qs = [(qnorm(t[0]), t) for t in band if qnorm(t[0])]
    cs = [(t[0], t) for t in band if CLOCK.match(t[0])]
    dd = [t[0].upper() for t in band if DD.match(t[0].upper().replace("S T", "ST"))]
    if not qs or not cs:
        return None
    q, qt = qs[0]
    c, ct = min(cs, key=lambda x: abs(x[1][1] - qt[1]) + abs(x[1][2] - qt[2]))
    if abs(ct[1] - qt[1]) > 0.25:
        return None
    mm, ss = map(int, CLOCK.match(c).groups())
    if mm > 15 or ss > 59:
        return None
    return {"q": q, "clock": mm * 60 + ss, "dd": dd[0] if dd else None}


def match_frames(ocr: dict, plays):
    """Align each frame to the last play snapped at or before its clock reading (down & distance breaks ties)."""
    g = plays[plays.play_type.isin(PLAY_TYPES) | plays.desc.str.contains("TOUCHDOWN|INTERCEPTED|FUMBLE", na=False)].copy()
    g["qs"] = g.quarter_seconds_remaining.astype(float)
    rows = []
    for f, toks in sorted(ocr.items()):
        t = int(f[2:7]) / 10
        r = read_scorebug(toks)
        if not r:
            rows.append({"f": f, "t": t})
            continue
        cand = g[(g.qtr == r["q"]) & (g.qs >= r["clock"])]
        if cand.empty:
            rows.append({"f": f, "t": t, **r})
            continue
        p = cand.iloc[-1]
        m = DD.match(r["dd"]) if r.get("dd") else None
        if m:
            dn = {"1ST": 1, "2ND": 2, "3RD": 3, "4TH": 4}[m.group(1)]
            yt = m.group(2)
            c2 = cand[(cand.qs <= r["clock"] + 75) & (cand.down == dn)]
            c2 = c2[c2.goal_to_go == 1] if yt in ("GOAL", "GL") else c2[c2.ydstogo.astype(str).str.replace(".0", "", regex=False) == yt]
            if len(c2):
                p = c2.iloc[-1]
        rows.append({"f": f, "t": t, **r, "play_id": int(p.play_id), "snap": int(p.qs)})
    return rows


def play_runs(rows):
    """Group consecutive frames on the same play; keep the longest run per play, in video order."""
    out, cur = [], None
    for r in rows:
        pid = r.get("play_id")
        if pid is None:
            cur = None
            continue
        if cur and cur["pid"] == pid:
            cur["fr"].append(r)
        else:
            cur = {"pid": pid, "fr": [r]}
            out.append(cur)
    best = {}
    for x in out:
        if x["pid"] not in best or len(x["fr"]) > len(best[x["pid"]]["fr"]):
            best[x["pid"]] = x
    return sorted(best.values(), key=lambda x: x["fr"][0]["t"])


def sheets(d: str, W: int = 480, cols: int = 4, rows_: int = 4):
    from PIL import Image, ImageDraw
    R = play_runs(json.loads(Path(d, "matched.json").read_text()))
    H, per = int(W * 9 / 16), (cols * rows_) // 2
    os.makedirs(f"{d}/psheets", exist_ok=True)
    for f in glob.glob(f"{d}/psheets/*"):
        os.remove(f)
    idx = []
    for s in range(0, len(R), per):
        sh = Image.new("RGB", (W * cols, H * rows_), "black")
        dr = ImageDraw.Draw(sh)
        for j, x in enumerate(R[s:s + per]):
            fr = x["fr"]
            pick = [fr[len(fr) // 3], fr[min(len(fr) - 1, (2 * len(fr)) // 3 + (1 if len(fr) > 2 else 0))]] if len(fr) > 1 else [fr[0], fr[0]]
            for k, r in enumerate(pick):
                pos = 2 * j + k
                X, Y = (pos % cols) * W, (pos // cols) * H
                sh.paste(Image.open(f"{d}/{r['f']}").resize((W, H)), (X, Y))
                dr.rectangle([X, Y, X + 170, Y + 16], fill="yellow")
                dr.text((X + 3, Y + 2), f"P{s + j + 1} {r['t']:.0f}s Q{r['q']} {r['clock'] // 60}:{r['clock'] % 60:02d}", fill="black")
            idx.append({"n": s + j + 1, "play_id": x["pid"], "t0": fr[0]["t"], "t1": fr[-1]["t"], "frames": [r["f"] for r in fr],
                        "q": fr[0]["q"], "clock": fr[0]["clock"], "dd": next((r.get("dd") for r in fr if r.get("dd")), None)})
        sh.save(f"{d}/psheets/p_{s:03d}.jpg", quality=85)
    Path(d, "plays.json").write_text(json.dumps(idx, indent=0))
    return idx


# ---------- notes -> film_intake document ----------
def latest_roster():
    import pandas as pd
    fs = sorted(glob.glob(str(ROOT / "data/historical/nflverse/roster_weekly_*_pulled_*.parquet")),
                key=lambda f: re.search(r"pulled_(\w+)\.parquet", f).group(1))
    R = pd.read_parquet(fs[-1])
    return R[R.week == R.groupby("team").week.transform("max")], int(R.week.max())


def convert(gid: str, plays_idx: list, notes: list, roster=None, roster_week=None, watched_at=None) -> dict:
    s, w, a, h = gid.split("_")
    man = json.loads((MANIFEST / f"video_manifest_{s}_wk{int(w):02d}.json").read_text())["videos"][gid]
    byn = {p["n"]: p for p in plays_idx}

    def name(team, num):
        if num is None or roster is None:
            return None
        x = roster[(roster.team == team) & (roster.jersey_number == num)]
        return x.full_name.iloc[0] if len(x) == 1 else None

    obs, tds = [], []
    for o in notes:
        p = byn[o["n"]]
        defender = o.get("role") == "defender"
        team = (h if o["off"] == a else a) if defender else o["off"]
        nm = o.get("nameplate") or name(team, o.get("num"))
        inf = list(o["inferred"])
        if o.get("num") is not None:
            src = "jersey nameplate" if o.get("nameplate") else f"the nflverse weekly roster (latest week on file, up to {roster_week}; jersey number lookup, not the play-by-play)"
            inf.append(f"{team} #{o['num']} identified as {nm} from {src}" if nm else f"{team} #{o['num']} not resolved on the roster")
        obs.append({"video_url": man["nfl_com"], "video_start_s": p["t0"], "video_end_s": p["t1"], "quarter": p["q"],
                    "game_clock": f"{p['clock'] // 60}:{p['clock'] % 60:02d}", "down_distance": p.get("dd"), "offense": o["off"],
                    "ball_carrier_or_target": None if defender else nm, "defender_seen": nm if defender else None,
                    "formation": None, "motion": None, "coverage_shell": None, "pressure_source": None, "qb_decision": None,
                    "result": o["result"], "yards": None, "visible": list(o["visible"]), "inferred": inf,
                    "visibility_limits": "sampled frames (1 every 1.5 s) from the official NFL.com highlight; clock and down read from the broadcast scorebug by OCR",
                    "confidence": o["conf"]})
        if "touchdown" in o["result"] and nm and not defender and o["conf"] >= 0.5:
            tds.append(nm)
    return {"game_id": gid,
            "analyst": {"name": "ghost6_frames", "model": "claude-opus-5-5 (Claude Code, Ghost6 thread) viewing sampled frames",
                        "operator": "Claude, at Rico's request", "watched_at": watched_at,
                        "method": "Headless browser played the official NFL.com video; one frame every 1.5 s was captured from the video element, "
                                  "the scorebug was read by local OCR (rapidocr) to align frames to plays, and Ghost6 looked at two frames per "
                                  "highlighted play. Not continuous full-motion viewing."},
            "videos": [{"url": man["nfl_com"], "title": man.get("title"), "channel": "NFL.com (official)", "youtube_mirror": man.get("url")}],
            "observations": obs,
            "answers": {f"Who was {a}'s most targeted receiver?": None, f"Who was {h}'s most targeted receiver?": None,
                        "Which player made the longest play from scrimmage?": None, "Which players scored touchdowns?": sorted(set(tds))},
            "answer_notes": "Highlights do not show every target, so most-targeted and longest-play are left null rather than guessed. "
                            "TD list = scorers identified on screen with confidence >= 0.5; it misses scorers the frames did not show clearly."}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("cmd", choices=["ocr", "match", "sheets", "convert"])
    ap.add_argument("--dir", required=True)
    ap.add_argument("--game")
    ap.add_argument("--notes")
    ap.add_argument("--watched-at")
    a = ap.parse_args(argv)
    if a.cmd == "ocr":
        print(a.dir, len(ocr_dir(a.dir)), "frames")
    elif a.cmd == "match":
        from postgame_review.pbp_log import load_season
        p = load_season(int(a.game.split("_")[0]))
        rows = match_frames(json.loads(Path(a.dir, "ocr.json").read_text()), p[p.game_id == a.game])
        Path(a.dir, "matched.json").write_text(json.dumps(rows))
        print(a.game, "frames", len(rows), "clock read", sum("q" in r for r in rows), "plays", len({r["play_id"] for r in rows if "play_id" in r}))
    elif a.cmd == "sheets":
        print(a.dir, len(sheets(a.dir)), "plays")
    else:
        s, w = a.game.split("_")[:2]
        R, wk = latest_roster()
        doc = convert(a.game, json.loads(Path(a.dir, "plays.json").read_text()), json.loads(Path(a.notes).read_text()), R, wk, a.watched_at)
        out = ROOT / "research" / "film_intake" / f"{s}_wk{int(w):02d}" / f"{a.game}.ghost6_frames.json"
        out.write_text(json.dumps(doc, indent=1) + "\n")
        print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
