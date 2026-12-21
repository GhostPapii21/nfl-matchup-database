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
    L += ["", "| Defender | Spot | Yards allowed a game | Catches a game | Targets | Games | Main leak |", "|---|---|---|---|---|---|---|"]
    for k, p in D["players"].items():
        L.append(f"| {p['name']} | {k} | {p.get('ypg', 'none')} | {p.get('rpg', 'none')} | {p.get('tgt', 0)} | {p.get('g', 0)} | {'***' if p.get('star') else ''} |")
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
    x = data.get("recent", {}).get(d)
    if x and x["weeks"]:
        rep = [f"{_words(z)} ({n} of {len(x['weeks'])})" for z, n in x["leaks"].items() if n > 1]
        L += ["", f"### What the {d} defense's last {len(x['weeks'])} finished maps showed (weeks {', '.join(map(str, x['weeks']))})", "",
              f"Leaked well past normal more than once: {', '.join(rep) or 'no zone'}.", ""]
        L += [f"- Week {f['week']} vs {f['off']}: {f['text']} ({f['seen_in']})" for f in x["findings"][:8]]
        L += ["", data["tests"]]
    return "\n".join(L)


def game(data: dict, g: dict) -> str:
    head = f"Data through week {data['through_week']}, pulled {data['pulled']}. Player spots are estimates. Matchup % is not a projection.\n\n"
    return head + side(data, g["home"], g["away"]) + "\n\n" + side(data, g["away"], g["home"]) + "\n"


def write(data: dict, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    for g in data["games"]:
        (out / f"{g['id']}.md").write_text(f"# {g['id']}\n\n" + game(data, g))
    return len(data["games"])
