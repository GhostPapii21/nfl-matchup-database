"""A plain-text brief of each matchup, so an AI can read the same map a person sees."""
from __future__ import annotations

from pathlib import Path

from . import model as M


def _words(z: str) -> str:
    d, s = z.split("_")
    return f"{'behind the line' if d == 'behind' else d} {s}"


def side(data: dict, d: str, o: str) -> str:
    D, O, m = data["def"][d], data["off"][o], data["picks"][d][o]
    P = D["pos"]
    L = [f"## {data['names'][d]} defense vs {data['names'][o]} offense", "",
         "Ranks: 1 allows the least, 32 the most. Left and right are the offense's.", "",
         "Allowed per game: " + "; ".join(f"{k} {v[0]} yards ({v[2]}), {v[1]} catches ({v[3]})" for k, v in P.items()) + ". "
         f"Slot {D['ypt']['slot'][0]} yards per target ({D['ypt']['slot'][1]}), outside {D['ypt']['outside'][0]} ({D['ypt']['outside'][1]}). "
         f"Pass {D['team']['pass'][0]} ({D['team']['pass'][1]}), rush {D['team']['rush'][0]} ({D['team']['rush'][1]}).", "",
         "| Zone | Yards a game | Catches | Rank | vs league | Targets |", "|---|---|---|---|---|---|"]
    for z, v in sorted(D["zones"]["ALL"].items(), key=lambda kv: -kv[1][4]):
        L.append(f"| {_words(z)} | {v[0]} | {v[1]} | {v[2]} | {v[4]:.2f} | {v[5]} |")
    L += defenders(data, d)
    L += ["", "| Offense player | Spot | Matchup | Best zone | Share of targets there | Last 5 yards | Last 5 targets | Snaps, last 2 |", "|---|---|---|---|---|---|---|---|"]
    for k, p in O["players"].items():
        x = m["m"].get(k)
        if x:
            snap = p.get("snap2")
            L.append(f"| {p['name']} ({p['pos']}) | {k} | {100 * (x[0] - 1):+.0f}% | {_words(M.ZONES[x[1]])} | {100 * x[2]:.0f}% | "
                     f"{p['yds5']} | {p['tgt5']} | {'unknown' if snap is None else f'{100 * snap:.0f}%'} |")
    nm = lambda k: O["players"][k]["name"] if k else "nobody clears the bar"
    L += ["", f"The numbers pick: breakout {nm(m['b'])}; edge {nm(m['e'])}.",
          "Personnel: " + ", ".join(f"{k} {100 * v:.0f}%" for k, v in sorted(O["packages"].items(), key=lambda kv: -kv[1])) + "."]
    r = data["reads"].get(f"{d}|{o}")
    for k in ("breakout", "edge"):
        if r and k in r:
            L.append(f"AI {k} read on file: {nm(r[k]['key'])}. {r[k]['why']}")
    L += produced(data, d) + mismatches(data, d, o) + roles(data, d, o) + quarterback(data, d, o) + receivers(data, d, o)
    x = data.get("recent", {}).get(d)
    if x and x["weeks"]:
        rep = [f"{_words(z)} ({n} of {len(x['weeks'])})" for z, n in x["leaks"].items() if n > 1]
        L += ["", f"### What the {d} defense's last {len(x['weeks'])} finished maps showed (weeks {', '.join(map(str, x['weeks']))})", "",
              f"Leaked well past normal more than once: {', '.join(rep) or 'no zone'}.", ""]
        L += [f"- Week {f['week']} vs {f['off']}: {f['text']} ({f['seen_in']})" for f in x["findings"][:8]]
        L += ["", data["tests"]]
    return "\n".join(L)


def defenders(data: dict, d: str) -> list[str]:
    D = data["def"][d]
    L = ["", "### In coverage, each defender's last seven games (Pro Football Reference charting)", "",
         "Rank 1 allows the fewest yards a game at his position among this week's drawn defenders. Weak means the worst quarter. *** is the main leak.", "",
         "| Defender | Spot | Games | Targets | Catches a game | Yards a game | Yards a target | TD | INT | Rating allowed | Missed tackles | Rank | Season yards a game | |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for k, p in D["players"].items():
        x = p.get("l7")
        if x and p["pos"] in ("CB", "LB", "S"):
            rank = f"{x['rank']} of {x['of']}" if "rank" in x else "too few throws"
            L.append(f"| {p['name']} | {k} | {x['g']} | {x['tgt']} | {x['rpg']} | {x['ypg']} | {x['ypt'] if x['ypt'] is not None else ''} | {x['td']} | {x['int']} | "
                     f"{x['rate'] if x['rate'] is not None else ''} | {x['mt']} | {rank} | {p.get('ypg', '')} | {' '.join(w for w, on in (('***', p.get('star')), ('weak', x.get('weak'))) if on)} |")
    for g, name in (("CB", "Cornerbacks"), ("LB", "Linebackers"), ("S", "Safeties")):
        c = D.get("cover7", {}).get(g)
        if c:
            L.append(("\n" if g == "CB" else "") + f"- {name}: average {c['ypg']} yards and {c['rpg']} catches a man each game, {c['ypt']} yards a target, rank {c['rank']} of {c['of']} teams ({c['n']} men).")
    a = data["avg7"]
    return L + ["", "The average starter allows: " + ", ".join(f"{name} {a[g]['ypg']} yards and {a[g]['rpg']} catches a game" for g, name in
                                                              (("CB", "corner"), ("LB", "linebacker"), ("S", "safety")) if g in a) + ".", "", data["weak_test"]]


def produced(data: dict, d: str) -> list[str]:
    """Game by game for the leaks and the worst quarter: what he allowed, and who produced for that offense that day."""
    P = [(k, p) for k, p in data["def"][d]["players"].items() if p.get("log") and (p.get("star") or p.get("l7", {}).get("weak"))]
    if not P:
        return []
    L = ["", f"### Who produced against {d}'s weak defenders", "",
         "Allowed is his own charting. The names are that offense's top two that day at the positions he covers, with season rank in receiving yards a game. "
         "Charting does not say who he allowed the yards to, so do not write that a player beat him unless you have watched it or read it.", ""]
    for k, p in P:
        L += [f"**{p['name']} ({k})**" + (f": {p['best']}." if p.get("best") else ""), "", "| Week | Opponent | He allowed | Their top producers |", "|---|---|---|---|"]
        L += [f"| {w} | {o} | {y} yards, {c} of {t}{f', {td} TD' if td else ''} | {'; '.join(f'{n} ({r}) {yy} yards' for n, r, yy, _ in top)} |" for w, o, t, c, y, td, top in p["log"]]
        L.append("")
    return L[:-1]


def mismatches(data: dict, d: str, o: str) -> list[str]:
    x = data.get("meet", {}).get(d, {}).get(o)
    if not x:
        return []
    D, O = data["def"][d]["players"], data["off"][o]["players"]
    L = ["", f"### Who is likely to draw {d}'s weak defenders (estimated coverage)", ""]
    for k in x["top"]:
        soft, s, pc = x["all"][k]
        m = D[s]["l7"]
        L.append(f"- **{O[k]['name']} ({O[k]['pos']})**: {pc}% likely near {D[s]['name']} ({D[s]['pos']}), who allows {m['ypg']} yards a game against {m['avg']} for the average, "
                 f"{m['rank']} of {m['of']}. All his likely coverage gives up {100 * (soft - 1):.0f}% more than average.")
    return L + ([] if x["top"] else [f"Nobody: no {o} regular is likely to see coverage at least 10% softer than average."]) + ["", data["meet_test"]]


def roles(data: dict, d: str, o: str) -> list[str]:
    out = [f"- {x}" for t in (d, o) for x in data.get("moves", {}).get(t, [])]
    for t, side in ((d, "def"), (o, "off")):
        out += [f"- {t} {p['name']} ({k}): {p['note']}." for k, p in data[side][t]["players"].items() if p.get("note")]
    return ["", "### Role changes and questionable players (snap counts, ESPN)", ""] + (out or ["None."])


def quarterback(data: dict, d: str, o: str) -> list[str]:
    q = data["off"][o].get("qb")
    if not q:
        return []
    L = ["", f"### {q['name']}, last {q['games']} games (measured)", ""]
    if not q["games"]:
        return L + ["No games with 10 or more dropbacks this season or last."]
    old = f" {q['old']} of them from last season." if q["old"] else ""
    L += [f"Games: {', '.join(q['ids'])}.{old} {q['cmp']} of {q['att']} for {q['yds']} yards, {q['td']} TD, {q['int']} INT, {q['sacks']} sacks, "
          f"{q['epa']:+.2f} EPA a dropback." + (f" Time to throw {q['ttt']} seconds, completions {q['cpoe']:+.1f} points against expected (Next Gen Stats, {q['ngs_g']} games)." if "ttt" in q else "")]
    split = [f"{w} {q[k][1]:+.2f} EPA on {q[k][0]}" for k, w in (("blitz", "blitzed"), ("calm", "not blitzed"), ("pa", "play action"), ("nopa", "no play action")) if q.get(k)]
    if split:
        L.append("Splits (FTN): " + "; ".join(split) + ".")
    L += ["", f"| Where he throws | Share | Completions | Yards | TD | INT | EPA | {d} yards allowed a game | {d} rank |", "|---|---|---|---|---|---|---|---|---|"]
    Z = data["def"][d]["zones"]["ALL"]
    for z, v in sorted(q["z"].items(), key=lambda kv: -kv[1][0]):
        L.append(f"| {_words(z)} | {100 * v[0] / q['zoned']:.0f}% | {v[1]} of {v[0]} | {v[2]} | {v[3]} | {v[4]} | {v[5]:+.2f} | {Z[z][0]} | {Z[z][2]} |")
    return L


def receivers(data: dict, d: str, o: str) -> list[str]:
    cov = data.get("cov", {}).get(d, {}).get(o)
    if not cov:
        return []
    D, O = data["def"][d]["players"], data["off"][o]["players"]
    L = ["", "### Routes (measured, targeted routes only) and likely coverage (estimated)", "", "| Player | Routes thrown to him | Likely defenders |", "|---|---|---|"]
    for k, who in cov.items():
        p, r = O[k], O[k].get("routes")
        rt = "none charted" if not r else f"{r['season']}{' with ' + r['with'] if r['with'] else ''}, {r['n']} targets: " + ", ".join(
            f"{n} {100 * t / r['n']:.0f}% ({c} for {y} yards)" for n, t, c, y in r["r"][:4])
        near = ", ".join(f"{D[s]['name']} ({s}) {v}%" for s, v in who)
        L.append(f"| {p['name']} ({k}) | {rt} | {near} |")
    return L


def sources(data: dict) -> str:
    return "\n".join(["## What each layer is", "", "| Layer | Label | Current to | Notes |", "|---|---|---|---|"] + [f"| {' | '.join(x)} |" for x in data["layers"]]) + "\n"


def game(data: dict, g: dict) -> str:
    head = f"Data through week {data['through_week']}, pulled {data['pulled']}. Player spots are estimates. Matchup % is not a projection.\n\n"
    head += "".join(n + "\n\n" for n in g.get("qb_note", []))
    return head + side(data, g["home"], g["away"]) + "\n\n" + side(data, g["away"], g["home"]) + "\n\n" + sources(data)


def write(data: dict, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    for g in data["games"]:
        (out / f"{g['id']}.md").write_text(f"# {g['id']}\n\n" + game(data, g))
    return len(data["games"])
