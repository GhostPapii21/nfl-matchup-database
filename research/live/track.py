"""Follow a live game from ESPN's public feed and set it beside the pregame numbers.

    python research/live/track.py --game 2026_16_HOU_PHI --event 401873140 [--watch]

Appends each new play once to plays.jsonl (never rewrites one). It reads the pregame file and
never changes it: a live game teaches the next forecast, not the one already made.
"""
import argparse, datetime as dt, json, time, urllib.request
from pathlib import Path

URL = "https://site.api.espn.com/apis/site/v2/sports/football/nfl/summary?event="


def fetch(event):
    with urllib.request.urlopen(URL + event, timeout=20) as r:
        return json.load(r)


def drives(d):
    x = d.get("drives") or {}
    out = list(x.get("previous") or [])
    cur = x.get("current")
    if cur and cur.get("id") not in {q.get("id") for q in out}:
        out.append(cur)
    return out


def store(d, folder):
    f = folder / "plays.jsonl"
    seen = {json.loads(l)["id"]: json.loads(l)["text"] for l in f.read_text().splitlines()} if f.exists() else {}
    now, new = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), []
    for dr in drives(d):
        for p in dr.get("plays", []):
            if p.get("text") and seen.get(p["id"]) != p["text"]:   # a corrected play is added, the first copy stays
                s = p.get("start", {})
                new.append({"id": p["id"], "seen_at": now, "drive": dr.get("id"), "team": dr.get("team", {}).get("abbreviation"),
                            "q": p.get("period", {}).get("number"), "clock": p.get("clock", {}).get("displayValue"),
                            "down": s.get("down"), "dist": s.get("distance"), "spot": s.get("possessionText"),
                            "yards": p.get("statYardage"), "type": p.get("type", {}).get("text"), "text": p["text"],
                            "away": p.get("awayScore"), "home": p.get("homeScore")})
    if new:
        with f.open("a") as h:
            h.writelines(json.dumps(n) + "\n" for n in new)
    return new


def box(d):
    out = {}
    names = {"passing": {"C/ATT": "ca", "YDS": "pass_yds", "TD": "ptd", "INT": "int"},
             "rushing": {"CAR": "car", "YDS": "rush_yds", "TD": "rtd"},
             "receiving": {"REC": "rec", "YDS": "rec_yds", "TGTS": "tgt", "TD": "retd"}}
    for t in d.get("boxscore", {}).get("players", []):
        for s in t["statistics"]:
            for a in s["athletes"] if s["name"] in names else []:
                r = out.setdefault(a["athlete"]["displayName"], {"team": t["team"]["abbreviation"]})
                for lab, v in zip(s["labels"], a["stats"]):
                    if lab in names[s["name"]]:
                        r[names[s["name"]][lab]] = v
                if "ca" in r:
                    r["cmp"], r["att"] = r["ca"].split("/")
    return out


def report(d, pre):
    c = d["header"]["competitions"][0]
    print(c["status"]["type"]["detail"], " ".join(f"{t['team']['abbreviation']} {t.get('score', 0)}" for t in c["competitors"]))
    b, skip = box(d), {"team"}
    for n, p in pre["players"].items():
        r = b.pop(n, {})
        print(f"  {p['team']} {n}: " + ", ".join(f"{k} {r.get(k, 0)} of {v}" for k, v in p.items() if k not in skip))
    for n, r in b.items():
        print("  not projected:", n, r)
    for dr in drives(d):
        print("  drive", dr.get("team", {}).get("abbreviation"), dr.get("description"), dr.get("displayResult"))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--game", required=True); a.add_argument("--event", required=True); a.add_argument("--watch", action="store_true")
    a = a.parse_args()
    folder = Path(__file__).parent / a.game
    pre = json.loads((folder / "pregame_blend.json").read_text())
    if not a.watch:
        d = fetch(a.event); store(d, folder); return report(d, pre)
    done, bad = None, 0
    while True:                                                    # prints only when a drive or the game ends
        try:
            d = fetch(a.event); bad = 0
        except Exception as e:
            bad += 1
            if bad == 10: print("feed unreachable for 5 minutes:", e, flush=True)
            time.sleep(30); continue
        store(d, folder)
        st = d["header"]["competitions"][0]["status"]["type"]
        fin = [x for x in drives(d) if x.get("displayResult")]
        ids = {x["id"] for x in fin}
        if done is not None:
            sc = " ".join(f"{t['team']['abbreviation']} {t.get('score', 0)}" for t in d["header"]["competitions"][0]["competitors"])
            for x in fin:
                if x["id"] not in done:
                    print(f"{st['detail']} | {sc} | {x['team']['abbreviation']} drive: {x.get('description')} -> {x['displayResult']}", flush=True)
        done = ids
        if st.get("completed"):
            print("FINAL", flush=True); return
        time.sleep(30)


if __name__ == "__main__":
    main()
