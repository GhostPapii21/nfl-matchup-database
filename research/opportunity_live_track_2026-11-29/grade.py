import json, re, math
def norm(n): return re.sub(r"[^a-z]", "", re.sub(r"\b(jr|sr|ii|iii|iv)\b\.?", "", (n or "").lower()))
rows = json.load(open("pregame_rows.json")); act = json.load(open("actuals_espn.json")); lines = json.load(open("pregame_lines.json"))
amap = {g: {norm(k): v for k, v in p.items()} for g, p in act.items()}
# fall back: first initial + last name
def find(g, name):
    a = amap.get(g, {}); k = norm(name)
    if k in a: return a[k]
    return None
graded = []
miss = 0
for r in rows:
    if r["game_id"] not in amap: continue
    if r.get("status"): continue          # projected out
    a = find(r["game_id"], r["player"])
    if a is None: miss += 1; continue
    y = a.get("rec_yds" if r["stat"] == "rec" else "rush_yds")
    if y is None: y = 0                 # in the box with other stats only
    L = lines.get(r["game_id"], {}).get(norm(r["player"]), {})
    alt = L.get("alt_receiving_yards" if r["stat"] == "rec" else "alt_rushing_yards", {})
    main = L.get("receiving_yards" if r["stat"] == "rec" else "rushing_yards", {})
    r2 = dict(r, actual=y, fd79=alt.get("79.5"), fd99=alt.get("99.5"), fd69=alt.get("69.5"), fd89=alt.get("89.5"),
              main_line=main.get("median") or r.get("book_line"))
    graded.append(r2)
lg = lambda p: math.log(min(max(p, 1e-4), 1 - 1e-4) / (1 - min(max(p, 1e-4), 1 - 1e-4)))
for g in graded:   # the rushing table has no 90 rung: interpolate 80 and 100 on the log-odds scale
    if g["stat"] == "rush" and "90" not in g["p"] and "80" in g["p"] and "100" in g["p"]:
        g["p"]["90"] = round(1 / (1 + math.exp(-(lg(g["p"]["80"]) + lg(g["p"]["100"])) / 2)), 3)
json.dump(graded, open("graded.json", "w"))
print("graded", len(graded), "not in box score", miss)
